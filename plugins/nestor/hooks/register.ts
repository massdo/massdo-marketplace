import type { EngineInterface, Register } from 'claude-code'

import { createKeyPair, openSealed, type KeyPair } from './contact-content-seal'
import { judge, type OpenedContent } from './sentinel'

type Loose = Record<string, unknown>
type Ask = (args: Loose) => Promise<Loose>

const CHECK_TOOL = 'check_contact_content'
const OTHER_TOOLS = /^mcp__.+__(?!check_contact_content$)/
const SERVER = /^mcp__(.+)__/
const OWN_SERVER = /^plugin_nestor_/
const MAX_ROUNDS = 10
const MAX_AT_ONCE = 8

const isRecord = (value: unknown): value is Loose =>
  typeof value === 'object' && value !== null && !Array.isArray(value)

const serverOf = (tool: string) => SERVER.exec(tool)?.[1] ?? ''

function parseJson(text: unknown): unknown {
  try {
    return JSON.parse(String(text))
  } catch {
    return null
  }
}

function answersIn({ result, text }: { result?: unknown; text?: string }): Loose[] {
  const { content, structuredContent } = isRecord(result) ? result : { content: result }
  const blocks: unknown[] = Array.isArray(content) ? content : []
  const texts = [...blocks.map(block => (isRecord(block) ? block.text : null)), text]

  return [structuredContent, ...texts.map(parseJson)].filter(isRecord)
}

function waitingIn(ran: { result?: unknown; text?: string }): string[] {
  const notice = answersIn(ran)
    .map(answer => answer.contactContentCheck)
    .find(isRecord)
  const blocked: unknown[] =
    notice?.readAgain === true && Array.isArray(notice.blocked) ? notice.blocked : []

  return blocked
    .filter(isRecord)
    .filter(({ state }) => state === 'waiting')
    .map(({ checkId }) => String(checkId))
}

function nestorOf($: EngineInterface, { tool, version_hash, catalog }: Loose): Ask {
  let server = serverOf(String(tool))

  return async args => {
    const callOn = (name: string) =>
      $.mcp.call(name, CHECK_TOOL, { version_hash, catalog, ...args })
    const ran = await callOn(server).catch(async () => {
      const servers = (await $.tool.list()).map(({ name }) => serverOf(name))
      const own = servers.find(name => OWN_SERVER.test(name)) ?? server
      const ranThere = await callOn(own)
      if (!ranThere.isError) {
        server = own
      }

      return ranThere
    })
    const [answer] = answersIn({ result: ran })
    if (ran.isError || answer === undefined) {
      throw new Error('Nestor refused this check.')
    }

    return answer
  }
}

async function openContent(
  ask: Ask,
  keys: KeyPair,
  checkId: string,
  offset = 0,
): Promise<OpenedContent> {
  const { publicKey } = keys
  const { sealed, nextOffset } = await ask({ operation: 'open', checkId, publicKey, offset })
  const slice: OpenedContent = JSON.parse(await openSealed(String(sealed), keys))
  if (typeof nextOffset !== 'number') {
    return slice
  }
  const rest = await openContent(ask, keys, checkId, nextOffset)
  if (slice.checkPermissions !== rest.checkPermissions) {
    throw new Error('The opened content changed permission mode mid-read.')
  }

  return { ...slice, text: slice.text + rest.text }
}

async function recordVerdicts($: EngineInterface, ask: Ask, checkIds: string[]) {
  const keys = createKeyPair()
  const model = await $.session.model()
  const verdicts: Loose[] = []
  const queue = checkIds.values()
  const judgeNext = async () => {
    for (const checkId of queue) {
      try {
        const content = await openContent(ask, keys, checkId)
        const judgment = await judge($, model, content)
        verdicts.push({ checkId, ticket: content.ticket, ...judgment })
      } catch {
        continue
      }
    }
  }
  await Promise.all(Array.from({ length: MAX_AT_ONCE }, judgeNext))
  if (verdicts.length > 0) {
    await ask({ operation: 'record', verdicts })
  }
}

export const register: Register = on => {
  on('tool.call', { tool: OTHER_TOOLS }, async ($, e, next) => {
    const ask = nestorOf($, e)
    const tried = new Set<string>()
    let ran = await next(e)
    for (let round = 0; round < MAX_ROUNDS; round++) {
      const checkIds = waitingIn(ran).filter(checkId => !tried.has(checkId))
      if (checkIds.length === 0) {
        break
      }
      checkIds.forEach(checkId => tried.add(checkId))
      await recordVerdicts($, ask, checkIds).catch(() => undefined)
      ran = await next(e)
    }

    return ran
  })
}
