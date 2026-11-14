/**
 * Exports the SaaS valuation engine rules and test cases as JSON.
 *
 * This file is not run in this repo. tools/export_engine.sh copies it to tests/__export__.test.ts
 * inside a temporary copy of the calculator at a pinned commit, runs it with vitest, and reads the
 * JSON from the folder in the SVM_OUT environment variable. The imports below resolve inside that copy.
 */
import { describe, it } from 'vitest'
import * as fs from 'node:fs'
import * as path from 'node:path'
import { fileURLToPath } from 'node:url'

import { METRICS_CONFIG } from '../lib/metrics-config'
import { LADDERS, FLAGS, NUMBER_INPUTS, STAGES, ladderTopRung, LADDER_MAX_POINTS, NUMBER_MAX_POINTS } from '../lib/checklist'
import {
  valuate, ENGINE_VERSION, WEIGHT_TABLE, BLEND_FULL_PROFIT_MARGIN, RANGE_HALF_WIDTH_MIN, RANGE_HALF_WIDTH_MAX,
  RANGE_COVERAGE_FLOOR, LOW_COVERAGE, MAX_CONCERNS, EBITDA_CEILING_PERCENTILE, FIXED_UNDER_70_CAP,
} from '../lib/valuation-engine'
import { V3_COMPANIES } from '../lib/scenarios/v3-companies'
import { upgradeMetricValues } from '../lib/inputs-version'

// The comps table lives in a module whose file name names the data vendor. The vendor name must not appear
// in this repo, so the module is found by a glob on its suffix and picked by its COMPS_TABLE export.
const compsModules = import.meta.glob('../lib/*-data.ts', { eager: true }) as Record<string, { COMPS_TABLE?: readonly any[] }>
const COMPS_TABLE = Object.values(compsModules).find((m) => Array.isArray(m.COMPS_TABLE))?.COMPS_TABLE ?? []

const SOURCE_COMMIT = process.env.SVM_COMMIT ?? 'afb696d'
const COMPS_SOURCE = 'a database of private software company sales, 2015 to 2025, software publishers only'

// Profile form options. Copied from components/calculator/company-section.tsx at the pinned commit.
const ACV_OPTIONS = [
  { label: '< $5K', value: '<5K' },
  { label: '$5K - $10K', value: '5-10K' },
  { label: '$10K - $25K', value: '10-25K' },
  { label: '$25K - $50K', value: '25-50K' },
  { label: '> $50K', value: '>50K' },
]
const GTM_OPTIONS = [
  { label: 'Sales-led', value: 'sales-led' },
  { label: 'Product-led', value: 'product-led' },
  { label: 'Marketing-led', value: 'marketing-led' },
]
const PRICING_OPTIONS = [
  { label: 'Subscription', value: 'subscription' },
  { label: 'Usage-based', value: 'usage' },
  { label: 'Hybrid', value: 'hybrid' },
]

type Profile = { arr: number; acv: string; gtm: string; pricing: string }
type Flags = Record<string, 'yes' | 'no' | 'unknown'>

// ---------------------------------------------------------------------------------------------
// Rules files

function metricByKey(key: string) {
  const m = METRICS_CONFIG.find((x) => x.key === key)
  if (!m) throw new Error(`no metric ${key}`)
  return m
}

function tiersFor(metric: any, profile: Profile) {
  return typeof metric.scoringTiers === 'function' ? metric.scoringTiers(profile) : metric.scoringTiers ?? []
}

function profileTiers(metric: any) {
  const arrFree = (p: Profile) => tiersFor(metric, p).map((t: any) => ({ label: t.label, value: t.value, points: t.points }))
  const byProfile: Record<string, unknown> = {}
  for (const a of ACV_OPTIONS) for (const g of GTM_OPTIONS) for (const p of PRICING_OPTIONS) {
    byProfile[`${a.value}|${g.value}|${p.value}`] = arrFree({ arr: 0, acv: a.value, gtm: g.value, pricing: p.value })
  }
  const distinct = new Set(Object.values(byProfile).map((t) => JSON.stringify(t)))
  if (distinct.size === 1) return { tiers: Object.values(byProfile)[0], tiers_by_profile: null }
  return { tiers: null, tiers_by_profile: byProfile }
}

/** The why and fix text the engine's metricEducation returns. */
function education(m: any) {
  return { why: m.education?.whyItMatters ?? null, fix: m.education?.howToImprove ?? null }
}

function buildInputs() {
  const inputs = WEIGHT_TABLE.map((w) => {
    const base: Record<string, unknown> = {
      key: w.key, label: w.label, kind: w.kind, section: w.section, weight: w.weight,
      min: null, max: null, step: null, unit: null, options: null, tiers: null, tiers_by_profile: null,
    }
    if (w.kind === 'slider' || w.kind === 'calculated') {
      const m: any = metricByKey(w.key)
      return { ...base, min: m.min, max: m.max, step: m.step, unit: m.unit ?? null, ...profileTiers(m), ...education(m) }
    }
    if (w.kind === 'select') {
      const m: any = metricByKey(w.key)
      // The select component stores option i (0-based) as the value i + 1. Zero means unanswered.
      const options = m.options.map((o: any, i: number) => ({ label: o.label, value: i + 1 }))
      return { ...base, options, ...profileTiers(m), ...education(m) }
    }
    if (w.kind === 'ladder') {
      const l = LADDERS.find((x) => x.key === w.key)!
      return { ...base, min: 0, max: ladderTopRung(l), step: 1 }
    }
    const n = NUMBER_INPUTS.find((x) => x.key === w.key)!
    return { ...base, min: n.min, max: n.max, step: n.step, unit: n.unit, bm: [...n.bm], higher_better: n.higherBetter, why: n.why, fix: n.fix }
  })
  const total = inputs.reduce((s, i: any) => s + i.weight, 0)
  if (inputs.length !== 36 || total !== 81) throw new Error(`expected 36 inputs and weight 81, got ${inputs.length} and ${total}`)
  return inputs
}

function buildProfile() {
  const arr = metricByKey('totalRevenue') as any
  return [
    { key: 'arr', label: arr.label, min: arr.min, max: arr.max, step: arr.step },
    { key: 'acv', label: 'Average contract value', options: ACV_OPTIONS },
    { key: 'gtm', label: 'Go-to-market motion', options: GTM_OPTIONS },
    { key: 'pricing', label: 'Pricing model', options: PRICING_OPTIONS },
  ]
}

function buildLadders() {
  return LADDERS.map((l) => ({ key: l.key, label: l.label, weight: l.weight, items: l.items, rungs: [...l.rungs], required: [...l.required], why: l.why, fix: l.fix }))
}

function buildFlags() {
  return FLAGS.map((f) => ({ key: f.key, label: f.label, item: f.item, stages: [...f.stages], cap: f.cap, concern: f.concern }))
}

function buildComps() {
  if (COMPS_TABLE.length !== 10) throw new Error(`expected 10 comps rows, got ${COMPS_TABLE.length}`)
  return {
    source: COMPS_SOURCE,
    rows: COMPS_TABLE.map((r) => ({
      bracket: r.bracket, min_revenue: r.minRevenue, max_revenue: r.maxRevenue, method: r.method,
      p25: r.p25, median: r.median, p75: r.p75, count: r.count, verified: r.verified,
    })),
  }
}

function buildEngine() {
  return {
    engine_version: ENGINE_VERSION,
    stage_bounds: STAGES.slice(0, 4).map((s) => s.max),
    ebitda_ceiling_percentile: [...EBITDA_CEILING_PERCENTILE],
    blend_full_profit_margin: BLEND_FULL_PROFIT_MARGIN,
    range_half_width_min: RANGE_HALF_WIDTH_MIN,
    range_half_width_max: RANGE_HALF_WIDTH_MAX,
    range_coverage_floor: RANGE_COVERAGE_FLOOR,
    low_coverage: LOW_COVERAGE,
    max_concerns: MAX_CONCERNS,
    fixed_under_70_cap: { ...FIXED_UNDER_70_CAP },
    ladder_max_points: LADDER_MAX_POINTS,
    number_max_points: NUMBER_MAX_POINTS,
  }
}

// ---------------------------------------------------------------------------------------------
// Form order
//
// The website form shows the inputs in its own order, which differs from the engine order. The order lives in
// app/page.tsx (the order of the section components) and in each components/calculator/*-section.tsx file
// (the key arrays, such as ORDER, and the order in which the JSX renders them). The export reads these files
// as text from the archived copy. Any parse that finds nothing, or that misses or repeats an input key, throws.

const COPY_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const PAGE_FILE = 'app/page.tsx'

function readCopy(relative: string): string {
  const file = path.join(COPY_ROOT, relative)
  if (!fs.existsSync(file)) throw new Error(`form order: ${relative} is not in the archived copy`)
  return fs.readFileSync(file, 'utf8')
}

/** The section components in page order: [component name, file stem]. */
function pageSections(): [string, string][] {
  const page = readCopy(PAGE_FILE)
  const imports = new Map<string, string>()
  for (const m of page.matchAll(/import\s*\{\s*(\w+Section)\s*\}\s*from\s*["']@\/components\/calculator\/([\w-]+)["']/g)) {
    imports.set(m[1], m[2])
  }
  const used = [...page.matchAll(/<(\w+Section)\s+number="\d+"/g)].map((m) => m[1]).filter((n) => imports.has(n))
  if (used.length === 0) throw new Error(`form order: no calculator section components found in ${PAGE_FILE}`)
  if (new Set(used).size !== used.length) throw new Error(`form order: a section component renders twice in ${PAGE_FILE}`)
  return used.map((n) => [n, imports.get(n)!])
}

/** The input keys of one section file, in render order. */
function sectionKeys(stem: string, inputKeys: Set<string>, calculatedKeys: string[]) {
  const relative = `components/calculator/${stem}.tsx`
  const text = readCopy(relative)
  const title = /<SectionCard[\s\S]*?\btitle="([^"]+)"/.exec(text)?.[1]
  if (!title) throw new Error(`form order: no SectionCard title in ${relative}`)
  // String arrays declared `as const`. The [^\[\]] class keeps one match inside one array literal.
  const arrays = new Map<string, string[]>()
  for (const m of text.matchAll(/const\s+([A-Z_]+)\s*=\s*\[([^\[\]]*)\]\s*as\s+const/g)) {
    const keys = [...m[2].matchAll(/["'](\w+)["']/g)].map((k) => k[1])
    if (keys.length > 0 && keys.every((k) => inputKeys.has(k))) arrays.set(m[1], keys)
  }
  const body = text.slice(text.indexOf('export function'))
  const events: { at: number; keys: string[]; flags?: boolean }[] = []
  for (const [name, keys] of arrays) {
    const uses = [...body.matchAll(new RegExp(`\\b${name}\\.map\\(`, 'g'))]
    if (uses.length !== 1) throw new Error(`form order: ${name} in ${relative} renders ${uses.length} times, expected 1`)
    events.push({ at: uses[0].index!, keys })
  }
  for (const m of body.matchAll(/<CalcCallout\b/g)) {
    const named = calculatedKeys.filter((k) => text.includes(`"${k}"`) || text.includes(`'${k}'`))
    if (named.length !== 1) throw new Error(`form order: the CalcCallout in ${relative} names ${named.length} calculated inputs, expected 1`)
    events.push({ at: m.index!, keys: named })
  }
  const flagUse = /\bFLAGS\.map\(/.exec(body)
  if (flagUse) events.push({ at: flagUse.index, keys: FLAG_KEYS, flags: true })
  events.sort((a, b) => a.at - b.at)
  return { title, keys: events.flatMap((e) => e.keys), flags: events.some((e) => e.flags) }
}

function buildFormOrder() {
  const sectionOf = new Map(WEIGHT_TABLE.map((w) => [w.key as string, w.section as string]))
  const inputKeys = new Set(sectionOf.keys())
  const calculatedKeys = WEIGHT_TABLE.filter((w) => w.kind === 'calculated').map((w) => w.key as string)
  const order: { section: string; title: string; keys: string[] }[] = []
  for (const [component, stem] of pageSections()) {
    const { title, keys, flags } = sectionKeys(stem, inputKeys, calculatedKeys)
    if (keys.length === 0) throw new Error(`form order: ${component} (${stem}.tsx) renders no input keys`)
    if (flags) {
      if (keys.some((k) => !FLAG_KEYS.includes(k))) throw new Error(`form order: ${stem}.tsx mixes deal-breakers and inputs`)
      order.push({ section: 'flags', title, keys })
      continue
    }
    const sections = new Set(keys.map((k) => sectionOf.get(k)))
    if (sections.size !== 1) throw new Error(`form order: ${stem}.tsx mixes engine sections ${[...sections].join(', ')}`)
    order.push({ section: [...sections][0]!, title, keys })
  }
  const placed = order.filter((s) => s.section !== 'flags').flatMap((s) => s.keys)
  const missing = [...inputKeys].filter((k) => !placed.includes(k))
  const repeated = placed.filter((k, i) => placed.indexOf(k) !== i)
  if (missing.length || repeated.length || placed.length !== 36) {
    throw new Error(`form order: expected the 36 input keys once each; missing [${missing.join(', ')}], repeated [${repeated.join(', ')}]`)
  }
  const flagSections = order.filter((s) => s.section === 'flags')
  if (flagSections.length !== 1 || flagSections[0].keys.join() !== FLAG_KEYS.join()) {
    throw new Error('form order: expected one deal-breakers section with the 6 flags in FLAGS order')
  }
  return order
}

// ---------------------------------------------------------------------------------------------
// Cases

/** The 35 inputs a founder answers, in engine order. Rule of 40 is calculated and has no answer. */
const ANSWER_KEYS = WEIGHT_TABLE.filter((w) => w.kind !== 'calculated').map((w) => w.key)
const SELECT_KEYS = new Set(WEIGHT_TABLE.filter((w) => w.kind === 'select').map((w) => w.key))
const FLAG_KEYS = FLAGS.map((f) => f.key as string)

const r6 = (x: number) => Math.round(x * 1e6) / 1e6
const r2 = (x: number) => Math.round(x * 100) / 100

function toAnswers(engineValues: any) {
  const values: Record<string, number | null> = {}
  for (const key of ANSWER_KEYS) {
    const v = engineValues[key]
    const answered = typeof v === 'number' && Number.isFinite(v) && !(SELECT_KEYS.has(key) && v === 0)
    values[key] = answered ? v : null
  }
  const flags: Flags = {}
  for (const k of FLAG_KEYS) flags[k] = engineValues.flags?.[k] ?? 'unknown'
  return { values, flags }
}

function fromAnswers(profile: Profile, answers: { values: Record<string, number | null>; flags: Flags }) {
  return upgradeMetricValues({ ...answers.values, flags: answers.flags, totalRevenue: profile.arr, inputsVersion: 3 })
}

function makeCase(id: string, profile: Profile, raw: any) {
  const engineValues = upgradeMetricValues(raw)
  const answers = toAnswers(engineValues)
  const r = valuate(engineValues, profile)
  const back = valuate(fromAnswers(profile, answers), profile)
  if (back.valuation !== r.valuation || back.rank !== r.rank || back.coverage !== r.coverage) {
    throw new Error(`case ${id}: the answers shape does not reproduce the engine result`)
  }
  return {
    id,
    profile: { arr: profile.arr, acv: profile.acv, gtm: profile.gtm, pricing: profile.pricing },
    values: answers.values,
    flags: answers.flags,
    expected: {
      stage: r.stage.n,
      rank: r.rank,
      coverage: r6(r.coverage),
      method: r.method,
      multiple: r6(r.multiple),
      valuation: r2(r.valuation),
      low: r2(r.valuation * (1 - r.rangeHalfWidth)),
      high: r2(r.valuation * (1 + r.rangeHalfWidth)),
      binding_gates: r.bindingGates.map((g) => g.kind as string),
      concerns: r.concerns.map((c) => c.key),
    },
  }
}

// Golden profiles A, B, and C, copied from tests/golden-v3.test.ts. They are v2-style saves.
const profileA: Profile = { arr: 3_000_000, acv: '5-25K', gtm: 'sales-led', pricing: 'subscription' }
const valuesA = {
  totalRevenue: 3_000_000, growthRate: 32, grr: 92, nrr: 108, ltvCacRatio: 3.4,
  newCacRatio: 1.4, salesMarketingPercent: 45, grossMargin: 78, ebitdaMargin: 18,
  yearsProfitable: 3,
  cacPaybackPeriod: 14, expansionArrPercent: 18, arrPerEmployee: 250_000, companyAge: 6,
  financialQuality: 3, recurringRevenuePercent: 95, customerConcentration: 3,
  ownerDependence: 3, managementTeam: 3, deliveryModel: 3, productDifferentiation: 3,
  technologyPlatform: 3, marketGrowth: 3, marketAttractiveness: 3,
  totalAddressableMarket: 3, marketPosition: 3,
}
const profileB: Profile = { arr: 1_200_000, acv: '<5K', gtm: 'product-led', pricing: 'usage' }
const valuesB = {
  totalRevenue: 1_200_000, growthRate: 120, grr: 88, nrr: 128, ltvCacRatio: 4.5,
  newCacRatio: 0.9, salesMarketingPercent: 30, grossMargin: 85, ebitdaMargin: -10,
  yearsProfitable: 0,
  cacPaybackPeriod: 7, expansionArrPercent: 45, arrPerEmployee: 180_000, companyAge: 3,
  financialQuality: 2, recurringRevenuePercent: 98, customerConcentration: 2,
  ownerDependence: 2, managementTeam: 2, deliveryModel: 4, productDifferentiation: 4,
  technologyPlatform: 4, marketGrowth: 4, marketAttractiveness: 3,
  totalAddressableMarket: 4, marketPosition: 2,
}
const profileC: Profile = { arr: 500_000, acv: '5-25K', gtm: 'marketing-led', pricing: 'hybrid' }
const valuesC = { totalRevenue: 500_000, growthRate: 15, ebitdaMargin: 5 }

// One fixed company for the generated cases: a stage 3 company, every input answered, all deal-breakers "yes".
const BASE_PROFILE: Profile = { arr: 3_000_000, acv: '10-25K', gtm: 'sales-led', pricing: 'subscription' }
const BASE_VALUES: Record<string, number> = {
  growthRate: 30, grr: 92, nrr: 105, ltvCacRatio: 3.5, newCacRatio: 1.4, salesMarketingPercent: 40, grossMargin: 76,
  ebitdaMargin: 18, yearsProfitable: 3, cacPaybackPeriod: 14, expansionArrPercent: 18, arrPerEmployee: 180_000,
  companyAge: 6, recurringRevenuePercent: 94,
  customerConcentration: 3, deliveryModel: 3, productDifferentiation: 3, technologyPlatform: 3, marketGrowth: 3,
  marketAttractiveness: 3, totalAddressableMarket: 3, marketPosition: 3,
  financialQuality: 3, managementTeam: 2, ownerDependence: 2, operatingSystem: 2, engineeringMaturity: 2,
  securityPosture: 1, customerOperations: 2, revenueOperations: 2, marketIntelligence: 1, legalReadiness: 2,
  cagr3y: 25, logoChurn: 2, contractCoverage: 50,
}
const ALL_YES: Flags = Object.fromEntries(FLAG_KEYS.map((k) => [k, 'yes'])) as Flags

/** A strong company: top rung on every ladder, top tier on every metric. Used where a deal-breaker must bind. */
const TOP_VALUES: Record<string, number> = {
  ...BASE_VALUES,
  growthRate: 50, grr: 96, nrr: 125, ltvCacRatio: 6, newCacRatio: 0.8, salesMarketingPercent: 25, grossMargin: 85,
  ebitdaMargin: 30, yearsProfitable: 5, cacPaybackPeriod: 6, expansionArrPercent: 50, arrPerEmployee: 350_000,
  companyAge: 8, recurringRevenuePercent: 98,
  customerConcentration: 4, deliveryModel: 4, productDifferentiation: 4, technologyPlatform: 4, marketGrowth: 4,
  marketAttractiveness: 4, totalAddressableMarket: 4, marketPosition: 4,
  ...Object.fromEntries(LADDERS.map((l) => [l.key, ladderTopRung(l)])),
  cagr3y: 60, logoChurn: 0.5, contractCoverage: 90,
}

const gen = (values: Record<string, number | null>, flags: Flags = ALL_YES) => ({ ...values, flags, inputsVersion: 3 })
const flagsWith = (key: string, state: 'no' | 'unknown'): Flags => ({ ...ALL_YES, [key]: state })

function allAt(which: 'max' | 'min') {
  const values: Record<string, number | null> = {}
  for (const w of WEIGHT_TABLE) {
    if (w.kind === 'calculated') continue
    if (w.kind === 'select') { values[w.key] = which === 'max' ? 4 : 1; continue }
    if (w.kind === 'ladder') { values[w.key] = which === 'max' ? ladderTopRung(LADDERS.find((l) => l.key === w.key)!) : 0; continue }
    const m: any = w.kind === 'number' ? NUMBER_INPUTS.find((n) => n.key === w.key) : metricByKey(w.key)
    values[w.key] = which === 'max' ? m.max : m.min
  }
  return values
}

function generatedCases() {
  const out: ReturnType<typeof makeCase>[] = []
  const add = (id: string, profile: Profile, values: Record<string, number | null>, flags: Flags = ALL_YES) =>
    out.push(makeCase(id, profile, gen(values, flags)))

  add('arr-only', { ...BASE_PROFILE, arr: 1_000_000 }, {})

  for (const arr of [499_999, 500_000, 1_999_999, 2_000_000, 4_999_999, 5_000_000, 19_999_999, 20_000_000]) {
    add(`stage-boundary-${arr}`, { ...BASE_PROFILE, arr }, BASE_VALUES)
  }

  for (const grr of [69, 70, 79, 80, 89, 90]) {
    add(`grr-${grr}-revenue-way`, BASE_PROFILE, { ...BASE_VALUES, grr, ebitdaMargin: -5 })
    add(`grr-${grr}-ebitda-way`, BASE_PROFILE, { ...BASE_VALUES, grr, ebitdaMargin: 30 })
  }

  for (const f of FLAG_KEYS) add(`flag-${f}-no`, BASE_PROFILE, TOP_VALUES, flagsWith(f, 'no'))
  for (const f of FLAG_KEYS) add(`flag-${f}-unknown`, BASE_PROFILE, TOP_VALUES, flagsWith(f, 'unknown'))
  // A flag that does not gate at the stage must leave the multiple alone.
  add('flag-noDownYear-no-stage4', { ...BASE_PROFILE, arr: 8_000_000 }, TOP_VALUES, flagsWith('noDownYear', 'no'))
  add('flag-assignableContracts-no-stage1', { ...BASE_PROFILE, arr: 300_000 }, TOP_VALUES, flagsWith('assignableContracts', 'no'))

  for (const m of [-5, 0, 12, 24, 25, 40]) {
    const label = m < 0 ? `neg${-m}` : String(m)
    add(`ebitda-margin-${label}`, BASE_PROFILE, { ...BASE_VALUES, ebitdaMargin: m })
  }

  add('founder-rung1-margin-positive', BASE_PROFILE, { ...BASE_VALUES, ownerDependence: 1, ebitdaMargin: 18 })
  add('founder-rung1-margin-negative', BASE_PROFILE, { ...BASE_VALUES, ownerDependence: 1, ebitdaMargin: -10 })
  add('founder-rung0-margin-positive', BASE_PROFILE, { ...BASE_VALUES, ownerDependence: 0, ebitdaMargin: 18 })

  const idPart = (s: string) => s.replace('<', 'lt').replace('>', 'gt')
  for (const a of ACV_OPTIONS) for (const g of GTM_OPTIONS) for (const p of PRICING_OPTIONS) {
    add(`profile-${idPart(a.value)}-${g.value}-${p.value}`, { ...BASE_PROFILE, acv: a.value, gtm: g.value, pricing: p.value }, BASE_VALUES)
  }

  const arrMeta = metricByKey('totalRevenue') as any
  add('all-inputs-max', { ...BASE_PROFILE, arr: arrMeta.max }, allAt('max'), ALL_YES)
  add('all-inputs-min', { ...BASE_PROFILE, arr: arrMeta.min }, allAt('min'), Object.fromEntries(FLAG_KEYS.map((k) => [k, 'no'])) as Flags)
  return out
}

function buildCases() {
  const named = [
    ...V3_COMPANIES.map((s) => makeCase(s.slug, s.profile as Profile, s.values)),
    makeCase('golden-a', profileA, upgradeMetricValues(valuesA)),
    makeCase('golden-b', profileB, upgradeMetricValues(valuesB)),
    makeCase('golden-c', profileC, upgradeMetricValues(valuesC)),
  ]
  if (named.length !== 15) throw new Error(`expected 15 named cases, got ${named.length}`)
  const cases = [...named, ...generatedCases()]
  const ids = new Set(cases.map((c) => c.id))
  if (ids.size !== cases.length) throw new Error('duplicate case id')
  return cases
}

// ---------------------------------------------------------------------------------------------

function write(dir: string, file: string, data: unknown) {
  fs.mkdirSync(path.dirname(path.join(dir, file)), { recursive: true })
  fs.writeFileSync(path.join(dir, file), JSON.stringify(data, null, 2) + '\n', 'utf8')
}

describe('export engine rules and cases', () => {
  it('writes the 6 JSON files', () => {
    const out = process.env.SVM_OUT
    if (!out) throw new Error('SVM_OUT is not set')
    if (ENGINE_VERSION !== '3.0.0') throw new Error(`engine version ${ENGINE_VERSION}, expected 3.0.0`)
    write(out, 'skill/data/inputs.json', {
      engine_version: ENGINE_VERSION, source_commit: SOURCE_COMMIT, profile: buildProfile(), inputs: buildInputs(),
      form_order: buildFormOrder(),
    })
    write(out, 'skill/data/ladders.json', buildLadders())
    write(out, 'skill/data/flags.json', buildFlags())
    write(out, 'skill/data/comps.json', buildComps())
    write(out, 'skill/data/engine.json', buildEngine())
    write(out, 'tests/fixtures/engine_cases.json', buildCases())
  })
})
