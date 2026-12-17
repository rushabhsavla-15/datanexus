import { TableScroll } from '@/components/ui/table'
import { useEffect, useState } from 'react'
import { Clock3 } from 'lucide-react'

import { apiFetch } from '@/api/client'

type Value = string | number | boolean | null
type Row = Record<string, Value>
type ActivityEvent = {
  id: string
  event_type: string
  event_at: string
  received_at: string
  image_id: number
  assignment_id: number
  version: number | null
  ready: boolean | null
  checksum?: string
  annotator_name: string | null
  project_name: string | null
  current_status: string | null
}
type TimelineEvent = Omit<ActivityEvent, 'image_id'> & {
  metadata?: { reason?: string }
}
type Page = { events: ActivityEvent[]; has_more: boolean }
type Summary = { activity: Row[]; snapshot: Row[] }

const endpoint = '/api/v1/annotation-activity'
const panel = 'rounded-xl border border-line-subtlest bg-bg-surface p-5'
const control = 'rounded-md border border-line-subtlest bg-bg-surface px-3 py-2 text-sm'
const columns = [
  ['submitted', 'Submitted'],
  ['validated', 'Validated'], ['rejected', 'Rejected'], ['resubmitted', 'Rework submitted'],
] as const
const backlog = [
  ['eligible', 'Eligible'], ['allocated', 'Total allocated'], ['pending_validation', 'Pending validation'],
  ['pending_rework', 'Pending rework'], ['unallocated', 'Unallocated'],
  ['unfinished_allocated', 'Unfinished allocated'], ['active_annotators', 'Active annotators'],
] as const
const states = ['PENDING', 'ANNOTATING', 'UPLOAD_PENDING', 'SUBMITTED', 'VERIFIED_COMPLETE', 'REJECTED', 'DUMPED']
const label = (value: Value | undefined) => typeof value === 'number' ? value.toLocaleString() : String(value ?? '—')
const actionName = (value: string) => value.toLowerCase().replaceAll('_', ' ').replace(/^./, first => first.toUpperCase())

export function AnnotationActivityPanel({ query, zone, selectAnnotator, selectProject }: {
  query: { project_id?: string; annotator_id?: string; first?: string; last?: string }
  zone: string | undefined
  selectAnnotator: (id: string) => void
  selectProject: (id: string) => void
}) {
  const [view, setView] = useState<'annotator' | 'project'>('annotator')
  const [assignment, setAssignment] = useState('')
  const [status, setStatus] = useState('')
  const [summary, setSummary] = useState<Summary>()
  const [feed, setFeed] = useState<ActivityEvent[]>([])
  const [hasMore, setHasMore] = useState(false)
  const [image, setImage] = useState<number>()
  const [history, setHistory] = useState<TimelineEvent[]>([])
  const [moreHistory, setMoreHistory] = useState(false)
  const [error, setError] = useState('')
  const [groupLimit, setGroupLimit] = useState(20)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const filters = {
    ...query,
    ...(assignment ? { assignment_id: assignment } : {}),
    ...(status ? { current_status: status } : {}),
  }
  const filterKey = JSON.stringify(filters)
  const formatTime = (value: Value | undefined) => value ? new Date(String(value)).toLocaleString(undefined, { timeZone: zone }) : '—'

  useEffect(() => {
    let active = true
    let pending = false
    let timer: number
    const scope = JSON.parse(filterKey)
    setSummary(undefined)
    setFeed([])
    setHasMore(false)
    async function refresh(initial: boolean) {
      if (pending) return
      pending = true
      try {
        const [stats, page] = await Promise.all([
          apiFetch<Summary>(`${endpoint}/summary`, { query: scope }),
          apiFetch<Page>(endpoint, { query: scope }),
        ])
        if (!active) return
        setSummary(stats)
        setFeed(old => {
          const visible = new Set(page.events.map(event => event.id))
          const last = page.events.at(-1)
          return [...page.events, ...(!initial && last ? old.filter(event =>
            !visible.has(event.id) && (event.received_at < last.received_at ||
              (event.received_at === last.received_at && event.id < last.id))) : [])]
        })
        if (initial || !page.has_more) setHasMore(page.has_more)
        setError('')
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Activity refresh failed')
      } finally { pending = false }
    }
    void refresh(true)
    timer = window.setInterval(() => { if (document.visibilityState === 'visible') void refresh(false) }, 15_000)
    return () => { active = false; window.clearInterval(timer) }
  }, [filterKey])

  useEffect(() => {
    if (image === undefined) return
    let active = true
    setHistory([])
    setMoreHistory(false)
    const refresh = () => apiFetch<{ events: TimelineEvent[]; has_more: boolean }>(`${endpoint}/images/${image}`)
      .then(data => {
        if (active) {
          setHistory(old => {
            const recent = new Set(data.events.map(event => event.id))
            return [...data.events, ...old.slice(50).filter(event => !recent.has(event.id))]
          })
          setMoreHistory(data.has_more)
        }
      }).catch(err => { if (active) setError(err.message) })
    void refresh()
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') void refresh() }, 15_000)
    return () => { active = false; window.clearInterval(timer) }
  }, [image])

  async function loadOlder() {
    const last = feed.at(-1)
    if (!last) return
    setLoadingOlder(true)
    try {
      const page = await apiFetch<Page>(endpoint, { query: { ...filters, before: last.received_at, before_id: last.id } })
      setFeed(old => [...old, ...page.events.filter(event => !old.some(row => row.id === event.id))])
      setHasMore(page.has_more)
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to load activity') }
    finally { setLoadingOlder(false) }
  }

  async function loadTimeline() {
    try {
      const page = await apiFetch<{ events: TimelineEvent[]; has_more: boolean }>(`${endpoint}/images/${image}`, { query: { offset: history.length } })
      setHistory(old => [...old, ...page.events.filter(event => !old.some(row => row.id === event.id))])
      setMoreHistory(page.has_more)
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to load timeline') }
  }

  const data = summary?.activity.filter(row => row.level === view) ?? []
  const total = summary?.activity.find(row => row.level === 'total')
  const snapshot = summary?.snapshot.find(row => row.level === 'total')
  const snapshots = new Map((summary?.snapshot ?? []).map(row => [`${row.level}:${row.project_id}:${row.annotator_id}`, row]))
  const chartRows = data.filter(row => Number(row.submitted) > 0)
    .sort((left, right) => Number(right.submitted) - Number(left.submitted)).slice(0, 6)
  const chartScale = Math.max(1, ...chartRows.map(row => Number(row.submitted)))
  const groups = [...data, ...(summary?.activity.filter(row => row.level === 'contribution' && (query.project_id || query.annotator_id)) ?? [])]
  return <section className="space-y-4" aria-label="Annotation activity">
    <div className={panel}>
      <div className="flex flex-wrap items-end gap-3">
        <button className={control} aria-pressed={view === 'annotator'} onClick={() => { setView('annotator'); setGroupLimit(20) }}>Annotator activity</button>
        <button className={control} aria-pressed={view === 'project'} onClick={() => { setView('project'); setGroupLimit(20) }}>Project activity</button>
        <label className="grid text-sm">Assignment ID
          <input className={control} type="text" inputMode="numeric" value={assignment}
            onChange={e => setAssignment(e.target.value.replace(/\D/g, ''))} />
        </label>
        <label className="grid text-sm">Current status
          <select className={control} aria-label="Current status" value={status} onChange={e => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {states.map(state => <option key={state} value={state}>{actionName(state)}</option>)}
          </select>
        </label>
        <p className="ml-auto text-sm text-txt-subtler"><Clock3 className="mr-1 inline size-4" /> Refreshes every 15 seconds</p>
      </div>

    </div>
    {error && <p role="alert" className="rounded border border-line-subtlest p-3">{error}</p>}
    {summary && <div className="summary-grid gap-3">
      {([
        ['Submitted in period', total?.submitted],
        ['Approved in period', total?.validated],
        ['Awaiting review now', snapshot?.pending_validation],
        ['Awaiting correction now', snapshot?.pending_rework],
      ] as const).map(([title, value]) => <div className={panel} key={title}>
        <p className="text-sm text-txt-subtler">{title}</p>
        <strong className="text-2xl tabular-nums">{label(value)}</strong>
      </div>)}
    </div>}
    <div className={panel}>
      <h2 className="mb-3 text-lg font-semibold">{view === 'annotator' ? 'Annotator activity and backlog' : 'Project activity and backlog'}</h2>
      {!summary ? <p>Loading activity…</p> : <div>
        <TableScroll>
        <table className="w-full text-left text-sm">
          <thead><tr className="border-y border-line-subtlest bg-bg-sunken">
            <th className="px-3 py-2">{view === 'annotator' ? 'Annotator' : 'Project'}</th>
            {[...columns, ...backlog].map(([key, title]) => <th key={key} className="min-w-28 px-3 py-2">{title}</th>)}
          </tr></thead>
          <tbody>
            <tr className="border-b border-line-subtlest font-semibold"><td className="px-3 py-2">Total</td>
              {columns.map(([key]) => <td className="px-3 py-2" key={key}>{label(total?.[key])}</td>)}
              {backlog.map(([key]) => <td className="px-3 py-2" key={key}>{label(snapshot?.[key])}</td>)}
            </tr>
            {groups.slice(0, groupLimit).map(row => {
              const key = `${row.level}:${row.project_id}:${row.annotator_id}`
              return <tr className="border-b border-line-subtlest" key={key}>
                <td className="min-w-44 px-3 py-2">
                  {row.annotator_name && <button className="text-primary underline" onClick={() => selectAnnotator(String(row.annotator_id))}>{row.annotator_name}</button>}
                  {row.project_name && <button className="block text-primary underline" onClick={() => selectProject(String(row.project_id))}>{row.project_name}</button>}
                  {!row.annotator_name && !row.project_name && 'Unlinked dataset'}
                </td>
                {columns.map(([metric]) => <td className="px-3 py-2" key={metric}>{label(row[metric])}</td>)}
                {backlog.map(([metric]) => <td className="px-3 py-2" key={metric}>{label(snapshots.get(key)?.[metric])}</td>)}
              </tr>
            })}
          </tbody>
        </table>
        </TableScroll>
        {groups.length > groupLimit && <button className={`${control} mt-3`} onClick={() => setGroupLimit(limit => limit + 20)}>Show more groups</button>}
      </div>}
    </div>
    {chartRows.length > 0 && <div className={panel}>
      <h2 className="mb-3 text-lg font-semibold">{view === 'annotator' ? 'Images submitted by annotator' : 'Images submitted by project'}</h2>
      {chartRows.map((row, index) => <div key={index} className="mb-2 grid grid-cols-[minmax(8rem,1fr)_3fr_3rem] items-center gap-3 text-sm">
        <span>{label(row.annotator_name ?? row.project_name)}</span>
        <div className="h-2 rounded bg-bg-sunken"><div className="h-full rounded bg-primary"
          style={{ width: `${100 * Number(row.submitted) / chartScale}%` }} /></div>
        <span className="text-right tabular-nums">{label(row.submitted)}</span>
      </div>)}
    </div>}
    {feed.length > 0 && <details className={panel}>
      <summary className="mb-3 cursor-pointer font-semibold">Workstation edit history</summary>
      {feed.map(event => <div key={event.id} className="grid gap-2 border-b border-line-subtlest py-2 text-sm sm:grid-cols-4">
        <button className="text-left font-semibold text-primary underline" onClick={() => setImage(event.image_id)}>Image {event.image_id}</button>
        <span>{actionName(event.event_type)} · v{event.version}</span>
        <span>{event.annotator_name} · {event.project_name ?? 'Unlinked dataset'} · Assignment {event.assignment_id}</span>
        <time dateTime={event.event_at}>{formatTime(event.event_at)}</time>
      </div>)}
      {hasMore && <button disabled={loadingOlder} onClick={loadOlder} className={`${control} mt-3`}>Load older revisions</button>}
    </details>}
    {image !== undefined && <section className={panel} aria-label="Image timeline">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-lg font-semibold">Image {image} activity timeline</h2>
        <button className={control} onClick={() => setImage(undefined)}>Close timeline</button>
      </div>
      <ol className="ml-2 space-y-3 border-l border-line-subtlest pl-5">
        {history.map(event => <li className="rounded-lg bg-bg-sunken p-3 text-sm" key={event.id}>
          <p className="font-semibold">{actionName(event.event_type)}{event.version ? ` · Version ${event.version}` : ''}</p>
          <p>{event.project_name ?? 'Unlinked dataset'} · Assignment {event.assignment_id} · {event.annotator_name}</p>
          <p>Occurred {formatTime(event.event_at)} · Received {formatTime(event.received_at)}</p>
          {event.current_status && <p>Current status {actionName(String(event.current_status))}</p>}
          {event.checksum && <p className="break-all font-mono text-xs">SHA-256 {event.checksum}</p>}
          {event.metadata?.reason && <p className="break-words">Reason {event.metadata.reason}</p>}
        </li>)}
      </ol>
      {moreHistory && <button className={`${control} mt-3`} onClick={loadTimeline}>Load older timeline entries</button>}
      {!history.length && <p className="text-sm text-txt-subtler">No accessible timeline events.</p>}
    </section>}
  </section>
}
