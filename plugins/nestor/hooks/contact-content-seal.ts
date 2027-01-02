const SEAL_INFO = 'nestor-contact-content-v1'
const KEY_BYTES = 32
const NONCE_BYTES = 12
const TAG_BYTES = 16
const CURVE_PRIME = 2n ** 255n - 19n
const MAC_PRIME = 2n ** 130n - 5n
const MAC_CLAMP = 0x0ffffffc0ffffffc0ffffffc0fffffffn
const CURVE_BASE = Uint8Array.from({ length: KEY_BYTES }, (_, index) => (index === 0 ? 9 : 0))
const CHACHA_WORDS = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574]
const CHACHA_TURNS = [
  [16, 12],
  [8, 7],
] as const
const CHACHA_ROUNDS = [
  [0, 4, 8, 12],
  [1, 5, 9, 13],
  [2, 6, 10, 14],
  [3, 7, 11, 15],
  [0, 5, 10, 15],
  [1, 6, 11, 12],
  [2, 7, 8, 13],
  [3, 4, 9, 14],
] as const

export type KeyPair = { secret: Uint8Array; publicBytes: Uint8Array; publicKey: string }

const utf8 = (text: string) => new TextEncoder().encode(text)

const toHex = (bytes: Uint8Array) =>
  [...bytes].map(byte => byte.toString(16).padStart(2, '0')).join('')

function concat(...parts: Uint8Array[]): Uint8Array {
  const joined = new Uint8Array(parts.reduce((size, part) => size + part.length, 0))
  let offset = 0
  for (const part of parts) {
    joined.set(part, offset)
    offset += part.length
  }

  return joined
}

const toNumber = (bytes: Uint8Array) =>
  bytes.reduceRight((number, byte) => (number << 8n) | BigInt(byte), 0n)

const toBytes = (number: bigint, size: number) =>
  Uint8Array.from({ length: size }, (_, index) => Number((number >> BigInt(8 * index)) & 255n))

const onCurve = (number: bigint) => ((number % CURVE_PRIME) + CURVE_PRIME) % CURVE_PRIME

function inverse(number: bigint): bigint {
  let result = 1n
  let base = onCurve(number)
  for (let exponent = CURVE_PRIME - 2n; exponent > 0n; exponent >>= 1n) {
    if (exponent & 1n) {
      result = onCurve(result * base)
    }
    base = onCurve(base * base)
  }

  return result
}

function x25519(secret: Uint8Array, point: Uint8Array): Uint8Array {
  const scalar = (toNumber(secret) & (2n ** 254n - 8n)) | 2n ** 254n
  const x1 = onCurve(toNumber(point) & (2n ** 255n - 1n))
  let [x2, z2, x3, z3] = [1n, 0n, x1, 1n]
  for (let bit = 254n; bit >= 0n; bit--) {
    const isSet = ((scalar >> bit) & 1n) === 1n
    if (isSet) {
      ;[x2, z2, x3, z3] = [x3, z3, x2, z2]
    }
    const sum = onCurve(x2 + z2)
    const difference = onCurve(x2 - z2)
    const crossed = onCurve(onCurve(x3 - z3) * sum)
    const straight = onCurve(onCurve(x3 + z3) * difference)
    const sumSquare = onCurve(sum * sum)
    const differenceSquare = onCurve(difference * difference)
    const gap = onCurve(sumSquare - differenceSquare)
    x3 = onCurve((crossed + straight) ** 2n)
    z3 = onCurve(x1 * onCurve((crossed - straight) ** 2n))
    x2 = onCurve(sumSquare * differenceSquare)
    z2 = onCurve(gap * (sumSquare + 121665n * gap))
    if (isSet) {
      ;[x2, z2, x3, z3] = [x3, z3, x2, z2]
    }
  }

  return toBytes(onCurve(x2 * inverse(z2)), KEY_BYTES)
}

async function sha256(bytes: Uint8Array): Promise<Uint8Array> {
  return new Uint8Array(await crypto.subtle.digest('SHA-256', bytes as Uint8Array<ArrayBuffer>))
}

async function hmac(key: Uint8Array, data: Uint8Array): Promise<Uint8Array> {
  const block = new Uint8Array(64)
  block.set(key.length > 64 ? await sha256(key) : key)
  const inner = await sha256(concat(block.map(byte => byte ^ 0x36), data))

  return sha256(concat(block.map(byte => byte ^ 0x5c), inner))
}

async function hkdf(secret: Uint8Array, salt: Uint8Array, size: number): Promise<Uint8Array> {
  const key = await hmac(salt, secret)
  let material = new Uint8Array()
  let last = new Uint8Array()
  for (let counter = 1; material.length < size; counter++) {
    last = new Uint8Array(await hmac(key, concat(last, utf8(SEAL_INFO), Uint8Array.of(counter))))
    material = new Uint8Array(concat(material, last))
  }

  return material.subarray(0, size)
}

const rotate = (word: number, bits: number) => (word << bits) | (word >>> (32 - bits))

function chacha20Block(key: Uint8Array, nonce: Uint8Array, counter: number): Uint8Array {
  const input = new DataView(concat(key, toBytes(BigInt(counter), 4), nonce).buffer)
  const given = Array.from({ length: 12 }, (_, index) => input.getInt32(4 * index, true))
  const start = Int32Array.of(...CHACHA_WORDS, ...given)
  const state = Int32Array.from(start)
  const word = (index: number) => state[index] ?? 0
  for (let round = 0; round < 10; round++) {
    for (const [a, b, c, d] of CHACHA_ROUNDS) {
      for (const [first, second] of CHACHA_TURNS) {
        state[a] = word(a) + word(b)
        state[d] = rotate(word(d) ^ word(a), first)
        state[c] = word(c) + word(d)
        state[b] = rotate(word(b) ^ word(c), second)
      }
    }
  }
  const output = new DataView(new ArrayBuffer(64))
  start.forEach((first, index) => output.setInt32(4 * index, first + word(index), true))

  return new Uint8Array(output.buffer)
}

function poly1305(key: Uint8Array, data: Uint8Array): Uint8Array {
  const factor = toNumber(key.subarray(0, 16)) & MAC_CLAMP
  let sum = 0n
  for (let offset = 0; offset < data.length; offset += 16) {
    const chunk = data.subarray(offset, offset + 16)
    sum = ((sum + toNumber(chunk) + (1n << BigInt(8 * chunk.length))) * factor) % MAC_PRIME
  }

  return toBytes(sum + toNumber(key.subarray(16, 32)), TAG_BYTES)
}

function decrypt(key: Uint8Array, nonce: Uint8Array, body: Uint8Array, tag: Uint8Array) {
  const padding = new Uint8Array((16 - (body.length % 16)) % 16)
  const lengths = concat(new Uint8Array(8), toBytes(BigInt(body.length), 8))
  const expected = poly1305(chacha20Block(key, nonce, 0), concat(body, padding, lengths))
  if (toHex(expected) !== toHex(tag)) {
    throw new Error('The sealed content was changed or was sealed for another key.')
  }
  const text = new Uint8Array(body.length)
  for (let offset = 0; offset < text.length; offset += 64) {
    const stream = chacha20Block(key, nonce, 1 + offset / 64)
    const chunk = body.subarray(offset, offset + 64)
    text.set(
      chunk.map((byte, index) => byte ^ (stream[index] ?? 0)),
      offset,
    )
  }

  return text
}

export function createKeyPair(): KeyPair {
  const secret = crypto.getRandomValues(new Uint8Array(KEY_BYTES))
  const publicBytes = x25519(secret, CURVE_BASE)

  return { secret, publicBytes, publicKey: toHex(publicBytes) }
}

export async function openSealed(sealed: string, keys: KeyPair): Promise<string> {
  const bytes = Uint8Array.from(atob(sealed), char => char.charCodeAt(0))
  const sender = bytes.subarray(0, KEY_BYTES)
  const material = await hkdf(
    x25519(keys.secret, sender),
    concat(sender, keys.publicBytes),
    KEY_BYTES + NONCE_BYTES,
  )

  return new TextDecoder().decode(
    decrypt(
      material.subarray(0, KEY_BYTES),
      material.subarray(KEY_BYTES),
      bytes.subarray(KEY_BYTES, -TAG_BYTES),
      bytes.subarray(-TAG_BYTES),
    ),
  )
}
