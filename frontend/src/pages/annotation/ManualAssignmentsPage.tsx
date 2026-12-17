import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FolderIcon,
  FolderOpenIcon,
  FolderPlusIcon,
  ChevronRightIcon,
  ChevronDownIcon,
  RefreshCwIcon,
  PlusIcon,
  UserPlusIcon,
  SearchIcon,
  ArrowUpIcon,
  CheckCircle2Icon,
  XCircleIcon,
  Trash2Icon,
  EyeIcon,
  Loader2Icon,
  HardDriveIcon,
  LockIcon,
  BellIcon,
  PauseIcon,
  PlayIcon,
  BanIcon,
  AlertTriangleIcon,
} from 'lucide-react'
import { toast } from 'sonner'

import { Topbar } from '@/components/layout/Topbar'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useAuth } from '@/lib/auth'
import { listNasFolders } from '@/api/nas'
import {
  getAnnotationOverview,
  createDataset,
  deleteDataset,
  triggerCatalogScan,
  listDatasetDirectories,
  getDatasetEligibleCount,
  createAssignment,
  listUsers,
  approveAssignmentCompletion,
  denyAssignmentCompletion,
  pauseAssignment,
  resumeAssignment,
  cancelAssignment,
  AnnotationOverviewResponse,
  AnnotationOverviewProject,
  DatasetDirectory,
  UserRecord,
} from '@/api/annotation'

function slugify(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, '_')
    .replace(/^_+|_+$/g, '')
}

function formatDate(iso?: string | null): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString(undefined, {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

export function ManualAssignmentsPage() {
  const { user } = useAuth()
  const [overview, setOverview] = useState<AnnotationOverviewResponse | null>(null)
  const [users, setUsers] = useState<UserRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [expandedIds, setExpandedIds] = useState<Record<number, boolean>>({})
  const [searchQuery, setSearchQuery] = useState('')

  // Create Annotation Project Modal State
  const [createOpen, setCreateOpen] = useState(false)
  const [projTitle, setProjTitle] = useState('')
  const [projSlug, setProjSlug] = useState('')
  const [slugEdited, setSlugEdited] = useState(false)
  const [assignedUnder, setAssignedUnder] = useState('')
  const [projDesc, setProjDesc] = useState('')
  const [remoteName, setRemoteName] = useState('nas_default')
  const [remotePath, setRemotePath] = useState('')
  const [creatingProject, setCreatingProject] = useState(false)

  // NAS Browser State inside Create Modal
  const [nasBrowsePath, setNasBrowsePath] = useState('')
  const [nasBrowseData, setNasBrowseData] = useState<{
    current_path: string
    parent_path?: string | null
    folders: string[]
  } | null>(null)
  const [nasLoading, setNasLoading] = useState(false)
  const [nasError, setNasError] = useState<string | null>(null)

  // Assign Task Modal State
  const [assignProject, setAssignProject] = useState<AnnotationOverviewProject | null>(null)
  const [assignDirs, setAssignDirs] = useState<DatasetDirectory[]>([])
  const [assignScope, setAssignScope] = useState<string>('__ALL__')
  const [assignScopeType, setAssignScopeType] = useState<'RECURSIVE' | 'DIRECT'>('RECURSIVE')
  const [eligibleCount, setEligibleCount] = useState<number | null>(null)
  const [loadingEligible, setLoadingEligible] = useState(false)
  const [selectedAnnotatorId, setSelectedAnnotatorId] = useState<string>('')
  const [requestedCount, setRequestedCount] = useState<string>('50')
  const [submittingAssign, setSubmittingAssign] = useState(false)
  const [unannotatedWarning, setUnannotatedWarning] = useState<{
    missingCount: number
    totalCount: number
    payload: {
      dataset_id: number
      annotator_id: number
      requested_count: number
      directory_scope: string
      scope_type: 'RECURSIVE' | 'DIRECT'
    }
  } | null>(null)

  const loadData = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    try {
      const [ov, userList] = await Promise.all([
        getAnnotationOverview(),
        listUsers().catch(() => [] as UserRecord[]),
      ])
      setOverview(ov)
      setUsers(userList.filter((u) => u.is_active && u.role === 'ANNOTATOR'))
      setError(null)
    } catch (err: unknown) {
      if (!silent) {
        setError(err instanceof Error ? err.message : 'Failed to load manual assignment overview')
      }
    } finally {
      if (!silent) setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadData()
  }, [loadData])

  // Auto-poll when any dataset is currently scanning
  const hasScanning = useMemo(
    () => overview?.projects.some((p) => p.catalog_state === 'SCANNING') ?? false,
    [overview]
  )

  useEffect(() => {
    if (!hasScanning) return
    const timer = window.setInterval(() => {
      loadData(true)
    }, 4000)
    return () => window.clearInterval(timer)
  }, [hasScanning, loadData])

  const loadNasFolder = useCallback(async (path: string) => {
    setNasLoading(true)
    setNasError(null)
    try {
      const res = await listNasFolders(path || undefined)
      setNasBrowseData({
        current_path: res.current_path || '',
        parent_path: res.parent_path,
        folders: res.folders || [],
      })
      setNasBrowsePath(res.current_path || '')
    } catch (err: unknown) {
      setNasError(err instanceof Error ? err.message : 'Failed to browse NAS directory')
    } finally {
      setNasLoading(false)
    }
  }, [])

  const openCreateModal = () => {
    const defRemote = overview?.default_remote || 'nas_default'
    setProjTitle('')
    setProjSlug('')
    setSlugEdited(false)
    setAssignedUnder(user?.username || 'admin')
    setProjDesc('')
    setRemoteName(defRemote)
    setRemotePath('')
    setNasBrowsePath('')
    setNasBrowseData(null)
    setNasError(null)
    setCreateOpen(true)
    loadNasFolder('')
  }

  const handleSelectNasFolder = (folderPath: string, folderName?: string) => {
    setRemotePath(folderPath)
    const derivedName = folderName || folderPath.split('/').filter(Boolean).pop() || 'annotation_project'
    if (!projTitle.trim()) {
      setProjTitle(derivedName)
    }
    if (!slugEdited) {
      setProjSlug(slugify(derivedName))
    }
    toast.success(`Selected NAS folder: ${folderPath}`)
  }

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!remotePath.trim()) {
      toast.error('Please select or enter a NAS folder path')
      return
    }
    const finalName = slugify(projSlug || projTitle || remotePath.split('/').pop() || 'project')
    if (!finalName) {
      toast.error('Please enter a valid project identifier')
      return
    }

    setCreatingProject(true)
    try {
      const created = await createDataset({
        title: projTitle.trim() || finalName,
        name: finalName,
        description: projDesc.trim() || undefined,
        assigned_under: assignedUnder.trim() || user?.username || 'admin',
        remote_name: remoteName.trim() || undefined,
        remote_path: remotePath.trim(),
        auto_scan: true,
      })
      toast.success(`Annotation project "${created.title || created.name}" created. Scanning NAS folder...`)
      setCreateOpen(false)
      setExpandedIds((prev) => ({ ...prev, [created.id]: true }))
      await loadData(true)
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : 'Failed to create annotation project')
    } finally {
      setCreatingProject(false)
    }
  }

  const openAssignModal = async (project: AnnotationOverviewProject) => {
    setAssignProject(project)
    setAssignScope('__ALL__')
    setAssignScopeType('RECURSIVE')
    setSelectedAnnotatorId('')
    setRequestedCount(String(Math.min(500, Math.max(1, project.available_images || 50))))
    setEligibleCount(project.available_images)
    try {
      const dirs = await listDatasetDirectories(project.id)
      setAssignDirs(dirs)
    } catch {
      setAssignDirs([])
    }
  }

  useEffect(() => {
    if (!assignProject) return
    const scope = assignScope === '__ALL__' ? '' : assignScope
    setLoadingEligible(true)
    getDatasetEligibleCount(assignProject.id, scope, assignScopeType)
      .then((res) => setEligibleCount(res.eligible_count))
      .catch(() => setEligibleCount(null))
      .finally(() => setLoadingEligible(false))
  }, [assignProject, assignScope, assignScopeType])

  const executeCreateAssignment = async (payload: {
    dataset_id: number
    annotator_id: number
    requested_count: number
    directory_scope: string
    scope_type: 'RECURSIVE' | 'DIRECT'
  }) => {
    setSubmittingAssign(true)
    try {
      await createAssignment(payload)
      toast.success('Annotation task assigned successfully')
      setUnannotatedWarning(null)
      setAssignProject(null)
      setExpandedIds((prev) => ({ ...prev, [payload.dataset_id]: true }))
      await loadData(true)
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : 'Failed to assign task')
    } finally {
      setSubmittingAssign(false)
    }
  }

  const handleAssignSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!assignProject) return
    if (!selectedAnnotatorId) {
      toast.error('Please select an annotator')
      return
    }
    const countNum = Number(requestedCount)
    if (!Number.isFinite(countNum) || countNum < 1) {
      toast.error('Please enter a valid image count (>= 1)')
      return
    }
    if (eligibleCount !== null && eligibleCount === 0) {
      toast.error('No unassigned eligible images remain in the selected folder')
      return
    }

    const scope = assignScope === '__ALL__' ? '' : assignScope
    const payload = {
      dataset_id: assignProject.id,
      annotator_id: Number(selectedAnnotatorId),
      requested_count: countNum,
      directory_scope: scope,
      scope_type: assignScopeType,
    }

    setSubmittingAssign(true)
    try {
      const check = await getDatasetEligibleCount(assignProject.id, scope, assignScopeType, countNum)
      const missingCount = check.selected_unannotated_count ?? 0
      if (missingCount > 0) {
        setUnannotatedWarning({
          missingCount,
          totalCount: Math.min(countNum, check.eligible_count),
          payload,
        })
        setSubmittingAssign(false)
        return
      }
    } catch {
      // Fallback to direct creation if pre-check fails
    }

    await executeCreateAssignment(payload)
  }

  const handleRescan = async (projectId: number) => {
    try {
      await triggerCatalogScan(projectId)
      toast.success('NAS folder catalog rescan queued')
      await loadData(true)
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : 'Failed to trigger catalog scan')
    }
  }

  const handleDeleteProject = async (project: AnnotationOverviewProject) => {
    if (
      !window.confirm(
        `Delete annotation project "${project.title}" and all its assignments? Images on NAS will be restored/preserved.`
      )
    ) {
      return
    }
    try {
      await deleteDataset(project.id)
      toast.success(`Project "${project.title}" deleted`)
      await loadData(true)
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : 'Failed to delete project')
    }
  }

  const handleApproveCompletion = async (assignmentId: number) => {
    try {
      await approveAssignmentCompletion(assignmentId)
      toast.success(`Assignment #${assignmentId} approved`)
      await loadData(true)
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : 'Failed to approve assignment')
    }
  }

  const handleDenyCompletion = async (assignmentId: number) => {
    const reason = window.prompt('Enter mandatory rejection reason & instructions:')
    if (reason === null) return
    if (!reason.trim()) {
      toast.error('Rejection comment is mandatory')
      return
    }
    try {
      await denyAssignmentCompletion(assignmentId, reason.trim())
      toast.success(`Assignment #${assignmentId} rejected — images moved to Rejected section`)
      await loadData(true)
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : 'Failed to deny completion')
    }
  }

  const handleAssignmentAction = async (
    assignmentId: number,
    action: 'pause' | 'resume' | 'cancel'
  ) => {
    try {
      if (action === 'pause') await pauseAssignment(assignmentId)
      else if (action === 'resume') await resumeAssignment(assignmentId)
      else {
        if (!window.confirm(`Cancel assignment #${assignmentId}? Unfinished images will be released.`)) {
          return
        }
        await cancelAssignment(assignmentId)
      }
      toast.success(`Assignment #${assignmentId} ${action}d`)
      await loadData(true)
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : `Failed to ${action} assignment`)
    }
  }

  const filteredProjects = useMemo(() => {
    if (!overview) return []
    const q = searchQuery.trim().toLowerCase()
    if (!q) return overview.projects
    return overview.projects.filter(
      (p) =>
        p.title.toLowerCase().includes(q) ||
        p.name.toLowerCase().includes(q) ||
        p.remote_path.toLowerCase().includes(q) ||
        p.assigned_under.toLowerCase().includes(q)
    )
  }, [overview, searchQuery])

  const allExpanded =
    filteredProjects.length > 0 && filteredProjects.every((p) => Boolean(expandedIds[p.id]))

  const toggleAll = () => {
    const nextState = !allExpanded
    const map: Record<number, boolean> = {}
    for (const p of filteredProjects) {
      map[p.id] = nextState
    }
    setExpandedIds(map)
  }

  return (
    <>
      <Topbar
        title="Manual Assignment"
        right={
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => loadData()} disabled={loading}>
              <RefreshCwIcon className={`mr-1.5 size-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </Button>
            <Button size="sm" onClick={openCreateModal}>
              <PlusIcon className="mr-1.5 size-4" /> Create Annotation Project
            </Button>
          </div>
        }
      />

      <div className="mx-auto flex w-full flex-col gap-5 page-gutter">
        <div>
          <h2 className="text-xl font-bold tracking-tight">Manual Annotation Assignments</h2>
          <p className="text-sm text-muted-foreground">
            Create annotation-only projects from existing NAS image folders—skipping data sourcing—and assign
            directory-scoped batches to annotators.
          </p>
        </div>

        {error && (
          <div className="rounded-md border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">
            {error}
          </div>
        )}

        {/* Pending Completion Approvals Banner */}
        {overview && overview.pending_completions.length > 0 && (
          <Card className="border-amber-300 bg-amber-50/70">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm text-amber-900">
                <BellIcon className="size-4 text-amber-600" />
                Pending Approvals ({overview.pending_completions.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {overview.pending_completions.map((pc) => (
                <div
                  key={pc.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-amber-200 bg-background p-3"
                >
                  <div className="flex flex-wrap items-center gap-3 text-xs">
                    <span className="font-mono font-semibold">#{pc.id}</span>
                    <span className="font-medium">{pc.annotator_username}</span>
                    <span className="text-muted-foreground">{pc.dataset_title}</span>
                    <Badge variant="outline" className="font-mono text-[10px]">
                      {pc.allocated_count}
                    </Badge>
                    <code className="text-[11px] text-muted-foreground">
                      {pc.directory_scope || '/'} ({pc.scope_type})
                    </code>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Button
                      size="sm"
                      className="h-7 bg-emerald-600 px-2.5 text-xs hover:bg-emerald-700"
                      onClick={() => handleApproveCompletion(pc.id)}
                    >
                      <CheckCircle2Icon className="mr-1 size-3.5" /> Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 px-2.5 text-xs text-destructive hover:text-destructive"
                      onClick={() => handleDenyCompletion(pc.id)}
                    >
                      <XCircleIcon className="mr-1 size-3.5" /> Reject
                    </Button>
                    <Button asChild size="sm" variant="secondary" className="h-7 px-2.5 text-xs">
                      <Link to={`/annotation/assignments/${pc.id}`} state={{ from: '/manual-assignments' }}>
                        Inspect
                      </Link>
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Badge variant="default" className="px-3 py-1 text-xs font-semibold">
              Projects ({filteredProjects.length})
            </Badge>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative w-60">
              <SearchIcon className="pointer-events-none absolute left-2.5 top-2.5 size-3.5 text-muted-foreground" />
              <Input
                placeholder="Search projects or NAS paths..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="h-8 pl-8 text-xs"
              />
            </div>
            <Button variant="outline" size="sm" onClick={toggleAll} disabled={filteredProjects.length === 0}>
              {allExpanded ? 'Collapse All' : 'Expand All'}
            </Button>
            <Button size="sm" onClick={openCreateModal}>
              <PlusIcon className="mr-1.5 size-3.5" /> Create Project
            </Button>
          </div>
        </div>

        {/* Projects Accordion List */}
        {loading && !overview ? (
          <Card>
            <CardContent className="flex items-center justify-center py-12 text-sm text-muted-foreground">
              <Loader2Icon className="mr-2 size-4 animate-spin" /> Loading annotation projects...
            </CardContent>
          </Card>
        ) : filteredProjects.length === 0 ? (
          <Card>
            <CardContent className="flex flex-col items-center justify-center py-12 text-center">
              <HardDriveIcon className="mb-3 size-9 text-muted-foreground/40" />
              <Button size="sm" onClick={openCreateModal}>
                <PlusIcon className="mr-1.5 size-4" /> Create Annotation Project
              </Button>
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-3">
            {filteredProjects.map((p) => {
              const isExpanded = Boolean(expandedIds[p.id])
              return (
                <Card key={p.id} className="overflow-hidden">
                  {/* Collapsed Header */}
                  <div
                    role="button"
                    tabIndex={0}
                    onClick={() => setExpandedIds((prev) => ({ ...prev, [p.id]: !prev[p.id] }))}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        setExpandedIds((prev) => ({ ...prev, [p.id]: !prev[p.id] }))
                      }
                    }}
                    className="flex cursor-pointer flex-wrap items-center justify-between gap-4 px-5 py-4 transition-colors hover:bg-muted/40"
                  >
                    <div className="flex min-w-[220px] flex-1 items-center gap-2.5">
                      {isExpanded ? (
                        <ChevronDownIcon className="size-4 shrink-0 text-muted-foreground" />
                      ) : (
                        <ChevronRightIcon className="size-4 shrink-0 text-muted-foreground" />
                      )}
                      {isExpanded ? (
                        <FolderOpenIcon className="size-5 shrink-0 text-amber-500" />
                      ) : (
                        <FolderIcon className="size-5 shrink-0 text-amber-500" />
                      )}
                      <span className="text-base font-semibold">{p.title}</span>
                      {p.catalog_state === 'SCANNING' && (
                        <Badge variant="secondary" className="gap-1 text-[10px]">
                          <Loader2Icon className="size-3 animate-spin" /> Scanning NAS...
                        </Badge>
                      )}
                      {p.pending_completion_count > 0 && (
                        <Badge className="bg-amber-100 text-amber-800 hover:bg-amber-100 text-[10px]">
                          {p.pending_completion_count} Approval Pending
                        </Badge>
                      )}
                    </div>

                    <div className="flex items-center gap-4">
                      <div className="w-40">
                        <div className="mb-1 flex justify-between text-xs">
                          <span className="text-muted-foreground">Progress</span>
                          <span className="font-semibold">{p.progress_percent}%</span>
                        </div>
                        <Progress value={p.progress_percent} className="h-1.5" />
                      </div>
                      <span className="text-xs font-medium text-primary">
                        {isExpanded ? 'Collapse' : 'Expand'}
                      </span>
                    </div>
                  </div>

                  {/* Expanded Body */}
                  {isExpanded && (
                    <div className="border-t bg-muted/15 px-5 py-4 space-y-4">
                      <div className="flex flex-wrap items-start justify-between gap-4">
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge variant={p.project_status === 'COMPLETED' ? 'default' : 'secondary'}>
                              {p.project_status}
                            </Badge>
                            <Badge
                              variant={
                                p.catalog_state === 'READY'
                                  ? 'outline'
                                  : p.catalog_state === 'ERROR'
                                    ? 'destructive'
                                    : 'secondary'
                              }
                            >
                              {p.catalog_state}
                            </Badge>
                            <span className="text-xs text-muted-foreground">
                              Identifier: <code className="rounded bg-muted px-1 py-0.5">{p.name}</code>
                            </span>
                          </div>
                          <div className="text-xs text-muted-foreground">
                            <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-foreground">
                              {p.remote_name}:{p.remote_path}
                            </code>
                          </div>
                          <div className="text-xs text-muted-foreground">
                            <span className="font-medium text-foreground">{p.assigned_under}</span>
                          </div>
                          {p.description && (
                            <p className="pt-1 text-xs text-muted-foreground">{p.description}</p>
                          )}
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          {p.catalog_state === 'SCANNING' ? (
                            <Button size="sm" variant="secondary" disabled>
                              <Loader2Icon className="mr-1.5 size-3.5 animate-spin" /> Scanning NAS...
                            </Button>
                          ) : p.available_images > 0 ? (
                            <Button size="sm" onClick={() => openAssignModal(p)}>
                              <UserPlusIcon className="mr-1.5 size-3.5" /> Assign to Annotator ({p.available_images}{' '}
                              Available)
                            </Button>
                          ) : (
                            <Button size="sm" variant="outline" disabled>
                              <LockIcon className="mr-1.5 size-3.5" /> All Images Assigned (0 Available)
                            </Button>
                          )}

                          <Button size="sm" variant="outline" onClick={() => handleRescan(p.id)}>
                            <RefreshCwIcon className="mr-1.5 size-3.5" /> Rescan Folder
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                            onClick={() => handleDeleteProject(p)}
                            title="Delete Project"
                          >
                            <Trash2Icon className="size-4" />
                          </Button>
                        </div>
                      </div>

                      {/* Stats Strip */}
                      <div className="grid grid-cols-2 gap-3 rounded-md border bg-background p-3 sm:grid-cols-5">
                        <div>
                          <span className="text-xs text-muted-foreground">Total Images:</span>{' '}
                          <strong className="text-sm">{p.total_images}</strong>
                        </div>
                        <div>
                          <span className="text-xs text-muted-foreground">Available:</span>{' '}
                          <strong className="text-sm text-primary">{p.available_images}</strong>
                        </div>
                        <div>
                          <span className="text-xs text-muted-foreground">Assigned:</span>{' '}
                          <strong className="text-sm text-amber-600">{p.assigned_images}</strong>
                        </div>
                        <div>
                          <span className="text-xs text-muted-foreground">Completed:</span>{' '}
                          <strong className="text-sm text-emerald-600">{p.completed_images}</strong>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs text-muted-foreground">Completion:</span>
                          <Progress value={p.progress_percent} className="h-1.5 flex-1" />
                          <strong className="text-xs">{p.progress_percent}%</strong>
                        </div>
                      </div>

                      {/* Assignments Table */}
                      <div>
                        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          Assignments in this Project ({p.assignments.length})
                        </h4>
                        {p.assignments.length === 0 ? (
                          <div className="rounded-md border border-dashed bg-background p-4 text-center text-xs text-muted-foreground">
                            No assignments created yet.{' '}
                            {p.available_images > 0 && p.catalog_state === 'READY'
                              ? 'Click "Assign to Annotator" above to assign images from a folder.'
                              : p.catalog_state === 'SCANNING'
                                ? 'Waiting for NAS catalog scan to finish.'
                                : 'Rescan the folder if new images were added.'}
                          </div>
                        ) : (
                          <div className="rounded-md border bg-background">
                            <Table>
                              <TableHeader>
                                <TableRow>
                                  <TableHead className="w-16">ID</TableHead>
                                  <TableHead>Directory Scope</TableHead>
                                  <TableHead>Annotator</TableHead>
                                  <TableHead>Allocated Images</TableHead>
                                  <TableHead>Progress</TableHead>
                                  <TableHead>Status</TableHead>
                                  <TableHead>Created</TableHead>
                                  <TableHead className="text-right">Action</TableHead>
                                </TableRow>
                              </TableHeader>
                              <TableBody>
                                {p.assignments.map((a) => (
                                  <TableRow key={a.id}>
                                    <TableCell className="font-mono text-xs">#{a.id}</TableCell>
                                    <TableCell className="font-mono text-xs">
                                      {a.directory_scope || '/'} ({a.scope_type})
                                    </TableCell>
                                    <TableCell className="text-xs font-medium">
                                      {a.annotator_username}
                                    </TableCell>
                                    <TableCell className="text-xs">{a.allocated_count} images</TableCell>
                                    <TableCell className="w-40">
                                      <div className="flex items-center gap-2">
                                        <Progress value={a.progress_percent} className="h-1.5 flex-1" />
                                        <span className="text-[11px] font-medium whitespace-nowrap">
                                          {a.completed_count}/{a.allocated_count} ({a.progress_percent}%)
                                        </span>
                                      </div>
                                    </TableCell>
                                    <TableCell>
                                      <Badge
                                        variant={
                                          a.status === 'COMPLETED'
                                            ? 'default'
                                            : a.status === 'CANCELLED'
                                              ? 'destructive'
                                              : 'secondary'
                                        }
                                        className="text-[10px]"
                                      >
                                        {a.status}
                                      </Badge>
                                    </TableCell>
                                    <TableCell className="text-xs text-muted-foreground">
                                      {formatDate(a.created_at)}
                                    </TableCell>
                                    <TableCell className="text-right">
                                      <div className="flex items-center justify-end gap-1">
                                        {['SUBMITTED_FOR_REVIEW', 'COMPLETION_REQUESTED'].includes(a.status) && (
                                          <>
                                            <Button
                                              size="sm"
                                              variant="outline"
                                              className="h-7 px-2 text-xs text-emerald-600 border-emerald-500/40"
                                              onClick={() => handleApproveCompletion(a.id)}
                                            >
                                              Approve
                                            </Button>
                                            <Button
                                              size="sm"
                                              variant="outline"
                                              className="h-7 px-2 text-xs text-destructive"
                                              onClick={() => handleDenyCompletion(a.id)}
                                            >
                                              Reject
                                            </Button>
                                          </>
                                        )}
                                        {['READY', 'IN_PROGRESS'].includes(a.status) && (
                                          <Button
                                            size="icon"
                                            variant="ghost"
                                            className="size-7"
                                            title="Pause Assignment"
                                            onClick={() => handleAssignmentAction(a.id, 'pause')}
                                          >
                                            <PauseIcon className="size-3.5" />
                                          </Button>
                                        )}
                                        {a.status === 'PAUSED' && (
                                          <Button
                                            size="icon"
                                            variant="ghost"
                                            className="size-7"
                                            title="Resume Assignment"
                                            onClick={() => handleAssignmentAction(a.id, 'resume')}
                                          >
                                            <PlayIcon className="size-3.5" />
                                          </Button>
                                        )}
                                        {['READY', 'IN_PROGRESS', 'PAUSED', 'PREPARING'].includes(a.status) && (
                                          <Button
                                            size="icon"
                                            variant="ghost"
                                            className="size-7 text-destructive hover:text-destructive"
                                            title="Cancel Assignment"
                                            onClick={() => handleAssignmentAction(a.id, 'cancel')}
                                          >
                                            <BanIcon className="size-3.5" />
                                          </Button>
                                        )}
                                        <Button asChild size="sm" variant="outline" className="h-7 px-2 text-xs">
                                          <Link
                                            to={`/annotation/assignments/${a.id}`}
                                            state={{ from: '/manual-assignments' }}
                                          >
                                            <EyeIcon className="mr-1 size-3" /> View
                                          </Link>
                                        </Button>
                                      </div>
                                    </TableCell>
                                  </TableRow>
                                ))}
                              </TableBody>
                            </Table>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </Card>
              )
            })}
          </div>
        )}
      </div>

      {/* Create Annotation-Only Project Modal with Live NAS Folder Picker */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <FolderPlusIcon className="size-5 text-primary" />
              Create Annotation Project from NAS
            </DialogTitle>
          </DialogHeader>

          <form onSubmit={handleCreateProject} className="space-y-5">
            {/* Step 1: Live NAS Explorer */}
            <div className="rounded-md border bg-muted/20 p-3.5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  NAS Folder
                </Label>
                <div className="flex items-center gap-1.5">
                  {nasBrowseData?.parent_path !== null && nasBrowseData?.parent_path !== undefined && (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      className="h-7 px-2 text-xs"
                      onClick={() => loadNasFolder(nasBrowseData.parent_path || '')}
                      disabled={nasLoading}
                    >
                      <ArrowUpIcon className="mr-1 size-3" /> Up
                    </Button>
                  )}
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    className="h-7 px-2 text-xs"
                    onClick={() => loadNasFolder(nasBrowsePath)}
                    disabled={nasLoading}
                  >
                    <RefreshCwIcon className={`mr-1 size-3 ${nasLoading ? 'animate-spin' : ''}`} /> Refresh
                  </Button>
                  {nasBrowsePath && (
                    <Button
                      type="button"
                      size="sm"
                      className="h-7 px-2.5 text-xs"
                      onClick={() => handleSelectNasFolder(nasBrowsePath)}
                    >
                      Select Current Folder
                    </Button>
                  )}
                </div>
              </div>

              <div className="flex items-center justify-between rounded border bg-background px-2.5 py-1.5 text-xs">
                <span className="font-mono text-muted-foreground">
                  {remoteName}:{nasBrowsePath || '/'}
                </span>
                {nasBrowseData && (
                  <span className="text-muted-foreground">
                    {nasBrowseData.folders.length} folders
                  </span>
                )}
              </div>

              {nasError ? (
                <div className="rounded border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive">
                  {nasError}
                </div>
              ) : nasLoading ? (
                <div className="flex items-center justify-center py-6 text-xs text-muted-foreground">
                  <Loader2Icon className="mr-2 size-4 animate-spin" /> Loading...
                </div>
              ) : (
                <div className="max-h-52 divide-y overflow-y-auto rounded border bg-background">
                  {!nasBrowseData || nasBrowseData.folders.length === 0 ? (
                    <div className="p-4 text-center text-xs text-muted-foreground">
                      No subfolders
                    </div>
                  ) : (
                    nasBrowseData.folders.map((folderName) => {
                      const folderPath = nasBrowsePath
                        ? `${nasBrowsePath.replace(/\/+$/, '')}/${folderName}`
                        : folderName
                      const isSelected = remotePath === folderPath
                      return (
                        <div
                          key={folderPath}
                          className={`flex items-center justify-between px-3 py-2 text-xs ${
                            isSelected ? 'bg-primary/10' : 'hover:bg-muted/40'
                          }`}
                        >
                          <button
                            type="button"
                            onClick={() => loadNasFolder(folderPath)}
                            className="flex flex-1 items-center gap-2 text-left font-medium hover:text-primary"
                          >
                            <FolderIcon className="size-4 shrink-0 text-amber-500" />
                            <span>{folderName}</span>
                          </button>
                          <div className="flex items-center gap-1.5">
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              className="h-6 px-2 text-[11px]"
                              onClick={() => loadNasFolder(folderPath)}
                            >
                              Open
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant={isSelected ? 'default' : 'outline'}
                              className="h-6 px-2 text-[11px]"
                              onClick={() => handleSelectNasFolder(folderPath, folderName)}
                            >
                              {isSelected ? 'Selected' : 'Select'}
                            </Button>
                          </div>
                        </div>
                      )
                    })
                  )}
                </div>
              )}
            </div>

            {/* Step 2: Project Details */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="manual-proj-title">Project Title *</Label>
                <Input
                  id="manual-proj-title"
                  required
                  placeholder="e.g. Shipping Container Annotation"
                  value={projTitle}
                  onChange={(e) => {
                    const v = e.target.value
                    setProjTitle(v)
                    if (!slugEdited) setProjSlug(slugify(v))
                  }}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="manual-proj-slug">Identifier (Slug) *</Label>
                <Input
                  id="manual-proj-slug"
                  required
                  placeholder="e.g. shipping_container_annotation"
                  value={projSlug}
                  onChange={(e) => {
                    setSlugEdited(true)
                    setProjSlug(e.target.value)
                  }}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="manual-proj-owner">Assigned Under</Label>
                <Input
                  id="manual-proj-owner"
                  placeholder="admin"
                  value={assignedUnder}
                  onChange={(e) => setAssignedUnder(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="manual-proj-remote">Rclone Remote</Label>
                <Input
                  id="manual-proj-remote"
                  value={remoteName}
                  onChange={(e) => setRemoteName(e.target.value)}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="manual-proj-path">NAS Folder Path *</Label>
              <Input
                id="manual-proj-path"
                required
                className="font-mono text-xs"
                placeholder="Select a folder above or enter relative NAS path"
                value={remotePath}
                onChange={(e) => setRemotePath(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="manual-proj-desc">Description / Annotator Guidelines</Label>
              <Textarea
                id="manual-proj-desc"
                rows={2}
                placeholder="Optional instructions, classes to annotate, etc."
                value={projDesc}
                onChange={(e) => setProjDesc(e.target.value)}
              />
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={creatingProject}>
                {creatingProject && <Loader2Icon className="mr-1.5 size-4 animate-spin" />}
                Create Project &amp; Scan Folder
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Assign Task to Annotator Modal */}
      <Dialog open={Boolean(assignProject)} onOpenChange={(open) => !open && setAssignProject(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <UserPlusIcon className="size-5 text-primary" />
              Assign Annotation Task
            </DialogTitle>
            <DialogDescription>
              Select a folder scope within <strong>{assignProject?.title}</strong> and assign images to an annotator.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleAssignSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <Label>Directory Scope</Label>
              <Select value={assignScope} onValueChange={setAssignScope}>
                <SelectTrigger>
                  <SelectValue placeholder="Choose directory..." />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="__ALL__">
                    / (Entire Project — {assignProject?.total_images ?? 0} total images)
                  </SelectItem>
                  {assignDirs
                    .filter((d) => d.normalized_path && d.normalized_path !== '/')
                    .map((d) => (
                      <SelectItem key={d.id} value={d.normalized_path}>
                        /{d.normalized_path} ({d.recursive_image_count} img
                        {d.recursive_json_count > 0 ? `, ${d.recursive_json_count} json` : ''})
                      </SelectItem>
                    ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label>Scope Matching</Label>
              <Select
                value={assignScopeType}
                onValueChange={(v) => setAssignScopeType(v as 'RECURSIVE' | 'DIRECT')}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="RECURSIVE">RECURSIVE (Include subdirectories)</SelectItem>
                  <SelectItem value="DIRECT">DIRECT (Only files directly in selected folder)</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="rounded-md border bg-muted/30 px-3 py-2 text-xs flex items-center justify-between">
              <span className="text-muted-foreground">Available Unassigned Images in Scope:</span>
              {loadingEligible ? (
                <Loader2Icon className="size-3.5 animate-spin text-muted-foreground" />
              ) : (
                <strong className="text-sm text-primary">{eligibleCount ?? '—'}</strong>
              )}
            </div>

            <div className="space-y-1.5">
              <Label>Annotator *</Label>
              <Select value={selectedAnnotatorId} onValueChange={setSelectedAnnotatorId}>
                <SelectTrigger>
                  <SelectValue placeholder={users.length ? 'Select annotator...' : 'No active annotators found'} />
                </SelectTrigger>
                <SelectContent>
                  {users.map((u) => (
                    <SelectItem key={u.id} value={String(u.id)}>
                      {u.username}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label htmlFor="assign-count-input">Images to Allocate *</Label>
                {eligibleCount !== null && eligibleCount > 0 && (
                  <button
                    type="button"
                    className="text-xs font-medium text-primary hover:underline"
                    onClick={() => setRequestedCount(String(eligibleCount))}
                  >
                    Use All ({eligibleCount})
                  </button>
                )}
              </div>
              <Input
                id="assign-count-input"
                type="number"
                min={1}
                max={eligibleCount ?? undefined}
                required
                value={requestedCount}
                onChange={(e) => setRequestedCount(e.target.value)}
              />
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setAssignProject(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={submittingAssign || eligibleCount === 0}>
                {submittingAssign && <Loader2Icon className="mr-1.5 size-4 animate-spin" />}
                Assign Task
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Missing Annotations Warning Dialog */}
      <Dialog open={Boolean(unannotatedWarning)} onOpenChange={(open) => !open && setUnannotatedWarning(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-amber-600">
              <AlertTriangleIcon className="size-5 shrink-0" />
              Missing Annotations Warning
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-2 text-sm text-muted-foreground">
            <p>
              <strong className="text-foreground">{unannotatedWarning?.missingCount}</strong> out of{' '}
              <strong className="text-foreground">{unannotatedWarning?.totalCount}</strong> image(s) in this
              assignment do not have annotation (<code className="text-xs">.json</code>) files.
            </p>
            <p>Will you still like to continue and send the assignment?</p>
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={submittingAssign}
              onClick={() => setUnannotatedWarning(null)}
            >
              No
            </Button>
            <Button
              type="button"
              disabled={submittingAssign}
              onClick={() => unannotatedWarning && executeCreateAssignment(unannotatedWarning.payload)}
            >
              {submittingAssign && <Loader2Icon className="mr-1.5 size-4 animate-spin" />}
              Yes, Continue &amp; Send
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
