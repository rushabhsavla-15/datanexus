import React, { useEffect, useState } from 'react'
import { useParams, Link, useNavigate, useSearchParams } from 'react-router-dom'
import {
  ArrowLeftIcon,
  PlusIcon,
  LayersIcon,
  ImageIcon,
  UserCheckIcon,
  HardDriveIcon,
  DatabaseIcon,
  RefreshCwIcon,
  SearchIcon,
  PlayIcon,
  PauseIcon,
  EyeIcon,
  SlidersIcon,
  SparklesIcon,
  SettingsIcon,
  Trash2Icon,
  ClipboardCheckIcon,
} from 'lucide-react'
import { toast } from 'sonner'

import { Topbar } from '@/components/layout/Topbar'
import { ManualAssignmentPanel } from '@/components/annotation/ManualAssignmentPanel'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { TableScroll, Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'

import {
  getProject,
  getProjectStatistics,
  getProjectImages,
  listProjectJobs,
  listProjectAssignments,
  listProjectReviews,
  createProjectJob,
  startProjectJob,
  pauseProjectJob,
  resumeProjectJob,
  cancelProjectJob,
  getProjectAssetEligibility,
  getProjectAssignmentOverview,
  createDynamicProjectBatches,
  listProjectVersions,
  createProjectVersion,
  updateProject,
  deleteProject,
  Project,
  ProjectStatistics,
  ProjectImageItem,
  ProjectJobItem,
  ProjectAssignmentItem,
  ProjectReviewItem,
  ProjectAssetEligibilitySummary,
  AssignmentOverviewResponse,
  DatasetVersion,
} from '@/api/projects'
import {
  listUsers,
  approveAssignmentCompletion,
  denyAssignmentCompletion,
  sendJobToAnnotation,
  UserRecord,
} from '@/api/annotation'
import {
  ProjectSourcesAdvancedSection,
  SourceAdvancedConfig,
} from '@/components/jobs/ProjectSourcesAdvancedSection'

const CONNECTOR_GROUPS = [
  {
    category: 'Public Benchmark Datasets',
    items: [
      { id: 'coco', name: 'COCO Dataset', desc: '80 standard object detection classes' },
      { id: 'open_images', name: 'Open Images V7', desc: 'Millions of real-world annotations' },
      { id: 'pascal_voc', name: 'Pascal VOC', desc: 'Standard 20-class object detection benchmark' },
      { id: 'visual_genome', name: 'Visual Genome', desc: 'Detailed scenes with bounding relationships' },
      { id: 'davis', name: 'DAVIS', desc: 'High-definition video object masks' },
      { id: 'sun_rgbd', name: 'SUN RGB-D', desc: 'Indoor scene RGB-D and depth frames' },
      { id: 'nuscenes', name: 'nuScenes', desc: 'Autonomous mobility camera sensors' },
      { id: 'kitti', name: 'KITTI Vision', desc: 'Autonomous driving stereoscopic vision' },
    ],
  },
  {
    category: 'ML Platforms & Hubs',
    items: [
      { id: 'kaggle', name: 'Kaggle Datasets', desc: 'Kaggle API dataset ingestion' },
      { id: 'roboflow', name: 'Roboflow Universe', desc: 'Pre-annotated computer vision datasets' },
    ],
  },
  {
    category: 'Web & Video Frame Acquisition',
    items: [
      { id: 'web', name: 'Web Image Search', desc: 'Targeted web crawler with relevance filter' },
      { id: 'youtube', name: 'YouTube Video Frames', desc: 'Frame extraction with scene detection' },
    ],
  },
  {
    category: 'Enterprise Storage',
    items: [
      { id: 'nas_share', name: 'NAS Network Share', desc: 'NFS/SMB directory scan and intake' },
    ],
  },
]

const TASK_OUTPUT_MAP: Record<string, { output: string; format: string; description: string }> = {
  OBJECT_DETECTION: {
    output: 'Bounding Boxes',
    format: 'YOLO (class x y w h) & Pascal VOC XML',
    description: 'Rectangular coordinates identifying object spatial boundaries and classes.',
  },
  INSTANCE_SEGMENTATION: {
    output: 'Instance Segmentation Masks',
    format: 'YOLO Polygons & LabelMe JSON',
    description: 'Precise individual object contour coordinates extracted from Meta SAM 3.1.',
  },
  SEMANTIC_SEGMENTATION: {
    output: 'Class Pixel Masks',
    format: 'PNG Class Masks & Polygons',
    description: 'Per-pixel categorization mapping every pixel in the image to a class.',
  },
  CLASSIFICATION: {
    output: 'Image Class Labels',
    format: 'Categorical Label per Image',
    description: 'Single or multi-label categorical tags assigned to the entire image.',
  },
  OCR: {
    output: 'Text & Text Regions',
    format: 'Oriented Text Polygons & String',
    description: 'Bounding text polygons paired with transcribed character text.',
  },
  KEYPOINT: {
    output: 'Keypoint Coordinates',
    format: 'Coordinate Tuples (x, y, v)',
    description: 'Landmark vertices, joints, and articulated skeletal coordinates.',
  },
}

const DEFAULT_NAS_VIDEO_FPS = 5

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>()
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()

  const [project, setProject] = useState<Project | null>(null)
  const [stats, setStats] = useState<ProjectStatistics | null>(null)
  const [jobs, setJobs] = useState<ProjectJobItem[]>([])
  const [assignments, setAssignments] = useState<ProjectAssignmentItem[]>([])
  const [reviews, setReviews] = useState<ProjectReviewItem[]>([])
  const [versions, setVersions] = useState<DatasetVersion[]>([])
  const [images, setImages] = useState<ProjectImageItem[]>([])
  const [imageTotal, setImageTotal] = useState(0)
  const [users, setUsers] = useState<UserRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const requestedTab = searchParams.get('tab')
  const activeTab = !requestedTab || requestedTab === 'export' ? 'overview' : requestedTab
  const setActiveTab = (tab: string) => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev)
      next.set('tab', tab)
      return next
    }, { replace: true })
  }

  // Asset Library State
  const [assetSearch, setAssetSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [sourceFilter] = useState('ALL')
  const [previewAsset, setPreviewAsset] = useState<ProjectImageItem | null>(null)
  const [currentPage, setCurrentPage] = useState(1)
  const [pageSize] = useState(48)
  const [eligibilitySummary, setEligibilitySummary] = useState<ProjectAssetEligibilitySummary | null>(null)
  const [filteredEligibilitySummary, setFilteredEligibilitySummary] = useState<ProjectAssetEligibilitySummary | null>(null)
  const [assignmentOverview, setAssignmentOverview] = useState<AssignmentOverviewResponse | null>(null)
  const [batchFormError, setBatchFormError] = useState<string | null>(null)

  // Dynamic Batch Creation Modal State
  const [showBatchModal, setShowBatchModal] = useState(false)
  const [batchUsesFilters, setBatchUsesFilters] = useState(false)
  const [batchTitlePrefix] = useState('Batch')
  const [imagesPerBatch, setImagesPerBatch] = useState(50)
  const [maxImagesToBatch, setMaxImagesToBatch] = useState<number>(50)
  const [selectedUser, setSelectedUser] = useState<number | 'unassigned'>('unassigned')
  const [submittingBatches, setSubmittingBatches] = useState(false)

  // Collect Data modal state
  const [showJobModal, setShowJobModal] = useState(false)
  const [jobQuery, setJobQuery] = useState('')
  const [useAutoSources, setUseAutoSources] = useState(true)
  const [jobSources, setJobSources] = useState<string[]>([])
  const [jobAdvancedConfig, setJobAdvancedConfig] = useState<SourceAdvancedConfig>({})
  const [jobTarget, setJobTarget] = useState<string>('')
  const [storageDestinationMode, setStorageDestinationMode] = useState<'local' | 'nas'>('nas')
  const [selectedNasPath, setSelectedNasPath] = useState<string>('')
  const [nasSourceFolder, setNasSourceFolder] = useState<string>('')
  const [nasMediaType, setNasMediaType] = useState<'images' | 'videos'>('images')
  const [nasVideoFps, setNasVideoFps] = useState(String(DEFAULT_NAS_VIDEO_FPS))
  const [nasAdaptiveEnabled, setNasAdaptiveEnabled] = useState<boolean>(false)
  const [nasCompareSize, setNasCompareSize] = useState<string>('160x90')
  const [nasPixelThreshold, setNasPixelThreshold] = useState<string>('20')
  const [nasSceneThreshold, setNasSceneThreshold] = useState<string>('0.015')
  const [nasMaxIntervalSec, setNasMaxIntervalSec] = useState<string>('')
  const [nasBrowserPath, setNasBrowserPath] = useState<string>('')
  const [nasBrowserFolders, setNasBrowserFolders] = useState<string[]>([])
  const [nasBrowserLoading, setNasBrowserLoading] = useState(false)
  const [submittingJob, setSubmittingJob] = useState(false)

  const loadNasSourceFolders = async (path: string) => {
    setNasBrowserLoading(true)
    try {
      const { listNasFolders } = await import('@/api/nas')
      const res = await listNasFolders(path)
      setNasBrowserPath(res.current_path || path)
      setNasBrowserFolders(res.folders || [])
    } catch {
      toast.error('Failed to browse NAS directories')
    } finally {
      setNasBrowserLoading(false)
    }
  }

  // AI Configuration State
  const [sam3Confidence, setSam3Confidence] = useState(0.5)
  const [sam3NmsIou, setSam3NmsIou] = useState(0.5)
  const [sam3MaskThreshold, setSam3MaskThreshold] = useState(0.5)
  const [sam3MaskFineness, setSam3MaskFineness] = useState(0.001)
  const [dedupEnabled, setDedupEnabled] = useState(true)
  const [dedupThreshold, setDedupThreshold] = useState(0.95)
  const [minBlurScore, setMinBlurScore] = useState(100.0)
  const [savingAiConfig, setSavingAiConfig] = useState(false)

  // Versions State
  const [showVersionModal, setShowVersionModal] = useState(false)
  const [versionTag, setVersionTag] = useState('')
  const [versionFormat, setVersionFormat] = useState('YOLO')
  const [versionDesc, setVersionDesc] = useState('')
  const [submittingVersion, setSubmittingVersion] = useState(false)
  const [selectedManifest, setSelectedManifest] = useState<any | null>(null)

  // Settings State
  const [settingsName, setSettingsName] = useState('')
  const [settingsDesc, setSettingsDesc] = useState('')
  const [settingsNasPath, setSettingsNasPath] = useState('')
  const [settingsTargetCount, setSettingsTargetCount] = useState<string>('')
  const [syncProjectGoal, setSyncProjectGoal] = useState<boolean>(true)
  const [taxonomyList, setTaxonomyList] = useState<any[]>([])
  const [newClassName, setNewClassName] = useState('')
  const [newClassSynonyms, setNewClassSynonyms] = useState('')
  const [savingSettings, setSavingSettings] = useState(false)
  const [showDeleteModal, setShowDeleteModal] = useState(false)

  const token = localStorage.getItem('nas_token') || ''
  const poolFilters = {
    status: statusFilter === 'ALL' ? undefined : statusFilter,
    source_type: sourceFilter === 'ALL' ? undefined : sourceFilter,
    search: assetSearch.trim() || undefined,
  }
  const hasPoolFilters = Boolean(poolFilters.status || poolFilters.source_type || poolFilters.search)

  const loadProjectData = async (background = false) => {
    if (!projectId) return
    if (!background) setError(null)
    try {
      const eligibility = getProjectAssetEligibility(projectId).catch(() => null)
      const filteredEligibility = hasPoolFilters
        ? getProjectAssetEligibility(projectId, poolFilters).catch(() => null)
        : eligibility
      const [projData, statsData, jobsData, assignmentsData, reviewsData, usersData, eligData, filteredEligData, versData, overviewData] =
        await Promise.all([
          getProject(projectId),
          getProjectStatistics(projectId).catch(() => null),
          listProjectJobs(projectId).catch(() => []),
          listProjectAssignments(projectId).catch(() => []),
          listProjectReviews(projectId).catch(() => []),
          listUsers().catch(() => []),
          eligibility,
          filteredEligibility,
          listProjectVersions(projectId).catch(() => []),
          getProjectAssignmentOverview(projectId).catch(() => null),
        ])

      setProject(projData)
      setStats(statsData)
      setJobs(jobsData)
      setAssignments(assignmentsData)
      setReviews(reviewsData)
      setUsers(usersData)
      setEligibilitySummary(eligData)
      setFilteredEligibilitySummary(filteredEligData)
      setVersions(versData)
      setAssignmentOverview(overviewData)

      if (projData && !background) {
        setSettingsName(projData.name || '')
        setSettingsDesc(projData.description || '')
        setSettingsNasPath(projData.nas_path || '')
        setSettingsTargetCount(String(projData.target_count || 100))
        setTaxonomyList(projData.label_taxonomy || [])
        setSelectedNasPath(projData.nas_path || '')
        setStorageDestinationMode(projData.storage_destination === 'local' ? 'local' : 'nas')

        const ai = projData.ai_config || {}
        setSam3Confidence(ai.sam3?.confidence_threshold ?? 0.5)
        setSam3NmsIou(ai.sam3?.nms_iou_threshold ?? 0.5)
        setSam3MaskThreshold(ai.sam3?.mask_threshold ?? 0.5)
        setSam3MaskFineness(ai.sam3?.mask_fineness ?? 0.001)
        setDedupEnabled(ai.dedup?.enabled ?? true)
        setDedupThreshold(ai.dedup?.threshold ?? 0.95)
        setMinBlurScore(ai.quality_filter?.min_blur_score ?? 100.0)
      }

      // Load images with current pagination and filters
      const imgRes = await getProjectImages(projectId, {
        pool_only: true,
        page: currentPage,
        page_size: pageSize,
        ...poolFilters,
      }).catch(() => ({ items: [], total: 0, page: 1, page_size: pageSize, total_pages: 1 }))

      setImages(imgRes.items || [])
      setImageTotal(imgRes.total || 0)
    } catch (err: any) {
      if (!background) setError(err?.message || 'Failed to load project details')
    } finally {
      if (!background) setLoading(false)
    }
  }

  useEffect(() => {
    loadProjectData()
  }, [projectId, statusFilter, sourceFilter, currentPage, pageSize, assetSearch])

  useEffect(() => {
    if (!projectId || !jobs.some((job) =>
      job.preparation_status === 'QUEUED'
      || /scheduled|discovering|running/i.test(job.status)
      || (/completed/i.test(job.status) && job.total_accepted > 0 && !job.preparation_status)
    )) return

    let cancelled = false
    let timer: number
    const refresh = async () => {
      try {
        const nextJobs = await listProjectJobs(projectId)
        if (cancelled) return
        const preparationChanged = nextJobs.some((job) =>
          job.preparation_status !== jobs.find((current) => current.id === job.id)?.preparation_status
        )
        setJobs(nextJobs)
        if (preparationChanged) void loadProjectData(true)
      } catch {
        if (!cancelled) timer = window.setTimeout(refresh, 5000)
      }
    }
    timer = window.setTimeout(refresh, 5000)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [projectId, jobs, statusFilter, sourceFilter, currentPage, pageSize, assetSearch])

  const retryPreparation = async (jobId: string) => {
    try {
      await sendJobToAnnotation(jobId)
      await loadProjectData()
      toast.success('Annotation preparation queued')
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : 'Could not retry annotation preparation')
    }
  }

  // Job Controls
  const handleJobAction = async (jobId: string, action: 'start' | 'pause' | 'resume' | 'cancel') => {
    if (!projectId) return
    try {
      if (action === 'start') await startProjectJob(projectId, jobId)
      else if (action === 'pause') await pauseProjectJob(projectId, jobId)
      else if (action === 'resume') await resumeProjectJob(projectId, jobId)
      else if (action === 'cancel') await cancelProjectJob(projectId, jobId)

      toast.success(`Job action "${action}" executed`)
      loadProjectData()
    } catch (err: any) {
      toast.error(err?.message || `Failed to ${action} job`)
    }
  }

  // Handle Sourcing Job Launch (Inheriting Project Config)
  const handleCreateJob = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!projectId) return
    if (!useAutoSources && jobSources.length === 0) {
      toast.error('Please select at least one data source connector or use Auto')
      return
    }

    setSubmittingJob(true)
    try {
      const advRel = jobAdvancedConfig?.general?.relevance_threshold
      const baseAiConfig = project?.ai_config ? { ...project.ai_config } : undefined
      if (advRel !== undefined && advRel !== null && !Number.isNaN(Number(advRel))) {
        const normRel = Number(advRel) > 1 && Number(advRel) <= 100 ? Number(advRel) / 100 : Number(advRel)
        if (baseAiConfig) {
          baseAiConfig.sam3 = {
            ...(baseAiConfig.sam3 || {}),
            confidence_threshold: normRel,
          }
        }
      }

      const config: Record<string, any> = {
        task_type: project?.task_type,
        storage_destination: storageDestinationMode,
        nas_path: storageDestinationMode === 'nas' ? selectedNasPath || project?.nas_path : undefined,
        ai_config: baseAiConfig ?? project?.ai_config,
        ...(jobAdvancedConfig || {}),
        ...(!useAutoSources && jobSources.includes('nas_share')
          ? {
              nas_share: {
                source_folder: nasSourceFolder,
                media_type: nasMediaType,
                ...(nasMediaType === 'videos' ? {
                  video_fps: Math.max(0.05, parseFloat(nasVideoFps) || DEFAULT_NAS_VIDEO_FPS),
                  max_frames_per_video: null,
                  adaptive_selection: nasAdaptiveEnabled,
                  compare_size: nasCompareSize.trim() || '160x90',
                  pixel_diff_threshold: Math.max(1, Math.min(255, parseInt(nasPixelThreshold, 10) || 20)),
                  scene_change_threshold: Math.max(0, Math.min(1, parseFloat(nasSceneThreshold) || 0.015)),
                  max_interval_s:
                    nasMaxIntervalSec.trim() !== '' && parseFloat(nasMaxIntervalSec) > 0
                      ? parseFloat(nasMaxIntervalSec)
                      : null,
                } : {}),
              },
            }
          : {}),
      }
      if (advRel !== undefined && advRel !== null && !Number.isNaN(Number(advRel))) {
        const normRel = Number(advRel) > 1 && Number(advRel) <= 100 ? Number(advRel) / 100 : Number(advRel)
        config.relevance_threshold = normRel
      }

      const parsedTarget = jobTarget ? parseInt(jobTarget, 10) : undefined
      const queryPayload = jobQuery.trim() || undefined
      const nasRunName = !useAutoSources && jobSources.includes('nas_share')
        ? `NAS ${nasMediaType} · ${nasSourceFolder.split('/').filter(Boolean).pop() || 'NAS root'}`
        : undefined

      // If user specified a target for this run and either syncProjectGoal is checked or project is at legacy default 1000
      if (parsedTarget && !isNaN(parsedTarget) && parsedTarget > 0) {
        if (syncProjectGoal || project?.target_count === 1000) {
          try {
            await updateProject(projectId, { target_count: parsedTarget })
          } catch (e) {
            console.error('Failed to sync project target count:', e)
          }
        }
      }

      await createProjectJob(projectId, {
        name: nasRunName || (queryPayload ? `${project?.name} - ${queryPayload.slice(0, 24)}` : `${project?.name} Collection Run`),
        query: queryPayload,
        sources: useAutoSources ? undefined : jobSources,
        target_count: parsedTarget && !isNaN(parsedTarget) ? parsedTarget : (project?.target_count || 100),
        config,
      })

      toast.success('Collection run dispatched with project taxonomy & storage inheritance!')
      setShowJobModal(false)
      setJobQuery('')
      setJobTarget('')
      setUseAutoSources(true)
      setJobSources([])
      setJobAdvancedConfig({})
      loadProjectData()
      setActiveTab('runs')
    } catch (err: any) {
      toast.error(err?.message || 'Failed to launch sourcing job')
    } finally {
      setSubmittingJob(false)
    }
  }

  // Dynamic Batch Sizing Calculation
  const poolTotal = eligibilitySummary?.pool_assets
  const poolAssignedCount = eligibilitySummary?.assigned_pool_assets
  const poolEligibleCount = eligibilitySummary?.eligible_assets || 0
  const poolUnavailableCount = poolTotal === undefined || poolAssignedCount === undefined
    ? undefined
    : poolTotal - poolAssignedCount - poolEligibleCount
  const filteredEligibleCount = hasPoolFilters ? filteredEligibilitySummary?.eligible_assets || 0 : poolEligibleCount
  const totalEligibleCount = batchUsesFilters ? filteredEligibleCount : poolEligibleCount
  const openPoolBatch = (useFilters = false) => {
    const available = useFilters ? filteredEligibleCount : poolEligibleCount
    setBatchUsesFilters(useFilters)
    setMaxImagesToBatch(Math.min(imagesPerBatch, available))
    if (imagesPerBatch > available) setImagesPerBatch(available)
    setBatchFormError(null)
    setShowBatchModal(true)
  }

  const effectiveBatchTotal = Math.max(0, Math.min(totalEligibleCount, maxImagesToBatch))

  const handleCreateDynamicBatches = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!projectId) return
    setBatchFormError(null)
    if (totalEligibleCount <= 0) {
      setBatchFormError('No unassigned images are available in this project.')
      return
    }
    if (selectedUser === 'unassigned' || !selectedUser) {
      setBatchFormError('Please select an annotator.')
      return
    }
    if (!maxImagesToBatch || maxImagesToBatch <= 0) {
      setBatchFormError('Total number of images must be a positive number.')
      return
    }
    if (maxImagesToBatch > totalEligibleCount) {
      setBatchFormError(`Requested total (${maxImagesToBatch}) exceeds available unassigned images (${totalEligibleCount}).`)
      return
    }
    if (!imagesPerBatch || imagesPerBatch <= 0) {
      setBatchFormError('Batch size must be a positive number.')
      return
    }
    if (imagesPerBatch > maxImagesToBatch) {
      setBatchFormError(`Batch size (${imagesPerBatch}) cannot exceed total images to assign (${maxImagesToBatch}).`)
      return
    }

    setSubmittingBatches(true)
    try {
      const resp = await createDynamicProjectBatches(projectId, {
        images_per_batch: imagesPerBatch,
        max_images: maxImagesToBatch,
        batch_title_prefix: batchTitlePrefix.trim() || 'Batch',
        annotator_user_id: selectedUser,
        select_all_matching: true,
        status_filter: batchUsesFilters ? poolFilters.status : undefined,
        source_type: batchUsesFilters ? poolFilters.source_type : undefined,
        search: batchUsesFilters ? poolFilters.search : undefined,
      })

      toast.success(
        `Assigned ${resp.total_images_batched} images across ${resp.total_batches_created} batch(es)!`
      )
      setShowBatchModal(false)
      setBatchFormError(null)
      loadProjectData()
    } catch (err: any) {
      const msg = err?.message || 'Failed to create batches'
      setBatchFormError(msg)
      toast.error(msg)
    } finally {
      setSubmittingBatches(false)
    }
  }

  // Save AI Configuration
  const handleSaveAiConfig = async () => {
    if (!projectId) return
    setSavingAiConfig(true)
    try {
      const updatedAiConfig = {
        sam3: {
          enabled: true,
          confidence_threshold: sam3Confidence,
          nms_iou_threshold: sam3NmsIou,
          mask_threshold: sam3MaskThreshold,
          mask_fineness: sam3MaskFineness,
        },
        dedup: {
          enabled: dedupEnabled,
          threshold: dedupThreshold,
        },
        quality_filter: {
          enabled: true,
          min_blur_score: minBlurScore,
        },
      }
      await updateProject(projectId, { ai_config: updatedAiConfig })
      toast.success('AI processing pipeline configuration saved successfully!')
      loadProjectData()
    } catch (err: any) {
      toast.error(err?.message || 'Failed to update AI configuration')
    } finally {
      setSavingAiConfig(false)
    }
  }

  // Create Dataset Version Snapshot
  const handleCreateVersion = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!projectId) return
    if (!versionTag.trim()) {
      toast.error('Version tag is required (e.g. v1.0)')
      return
    }
    setSubmittingVersion(true)
    try {
      const newV = await createProjectVersion(projectId, {
        version_tag: versionTag.trim(),
        export_format: versionFormat,
        description: versionDesc.trim() || undefined,
      })
      toast.success(`Dataset Version "${newV.version_tag}" frozen and certified!`)
      setShowVersionModal(false)
      setVersionTag('')
      setVersionDesc('')
      loadProjectData()
      setActiveTab('versions')
    } catch (err: any) {
      toast.error(err?.message || 'Failed to freeze version snapshot')
    } finally {
      setSubmittingVersion(false)
    }
  }

  // Save Settings & Taxonomy
  const handleSaveSettings = async () => {
    if (!projectId) return
    setSavingSettings(true)
    try {
      const parsedGoal = settingsTargetCount.trim() ? parseInt(settingsTargetCount.trim(), 10) : undefined
      await updateProject(projectId, {
        name: settingsName.trim(),
        description: settingsDesc.trim(),
        nas_path: settingsNasPath.trim() || undefined,
        target_count: parsedGoal && !isNaN(parsedGoal) && parsedGoal > 0 ? parsedGoal : project?.target_count,
        label_taxonomy: taxonomyList,
        target_labels: taxonomyList.map((t) => t.name),
      })
      toast.success('Project settings and label taxonomy updated!')
      loadProjectData()
    } catch (err: any) {
      toast.error(err?.message || 'Failed to update settings')
    } finally {
      setSavingSettings(false)
    }
  }

  const handleAddTaxonomyClass = () => {
    const cName = newClassName.trim().toLowerCase()
    if (!cName) return
    if (taxonomyList.some((t) => t.name.toLowerCase() === cName)) {
      toast.error('Class already exists in taxonomy')
      return
    }
    const syns = newClassSynonyms.split(',').map((s) => s.trim()).filter(Boolean)
    const newItem = {
      id: taxonomyList.length,
      name: cName,
      synonyms: syns,
      prompts: [cName, ...syns],
    }
    setTaxonomyList([...taxonomyList, newItem])
    setNewClassName('')
    setNewClassSynonyms('')
  }

  const handleRemoveTaxonomyClass = (index: number) => {
    setTaxonomyList(taxonomyList.filter((_, i) => i !== index).map((item, i) => ({ ...item, id: i })))
  }

  const handleDeleteProject = async () => {
    if (!projectId) return
    try {
      await deleteProject(projectId)
      toast.success('Project deleted successfully')
      navigate('/projects')
    } catch (err: any) {
      toast.error(err?.message || 'Failed to delete project')
    }
  }

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <RefreshCwIcon className="size-6 animate-spin text-muted-foreground" />
      </div>
    )
  }

  if (error || !project) {
    return (
      <div className="p-8 text-center space-y-4">
        <h2 className="text-xl font-bold text-destructive">Failed to Load Project</h2>
        <p className="text-sm text-muted-foreground">{error || 'Project not found.'}</p>
        <Button asChild variant="outline">
          <Link to="/projects">Return to Projects</Link>
        </Button>
      </div>
    )
  }

  const collectionPct = stats?.target_count
    ? Math.min(100, Math.round(((stats.total_curated || 0) / stats.target_count) * 100))
    : 0

  const annotationPct = stats?.total_curated
    ? Math.min(100, Math.round(((stats.items_approved || 0) / Math.max(1, stats.total_curated)) * 100))
    : 0

  const taskInfo = TASK_OUTPUT_MAP[project.task_type] || TASK_OUTPUT_MAP['OBJECT_DETECTION']

  return (
    <>
      <Topbar
        title={project.name}
        left={
          <Button asChild variant="ghost" size="sm">
            <Link to="/projects">
              <ArrowLeftIcon className="size-4 mr-1.5" /> Projects
            </Link>
          </Button>
        }
      />

      <div className="page-gutter w-full space-y-6 @container/project">
        {/* Project Header Banner with Single Task Contract */}
        <div className="flex flex-wrap items-start justify-between gap-4 p-3 sm:p-5 rounded-xl border bg-card/60 backdrop-blur-xs shadow-xs">
          <div className="min-w-0 flex-[1_1_28rem] space-y-1.5">
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              <span className="font-mono text-xs px-2 py-0.5 rounded-md bg-muted font-bold text-muted-foreground">
                {project.project_code}
              </span>
              <h1 className="min-w-0 max-w-full wrap-anywhere text-xl font-bold text-foreground tracking-tight">{project.name}</h1>
              <Badge variant="outline" className="text-xs uppercase font-semibold">
                {project.status}
              </Badge>
              <Badge className="bg-primary-lightest text-primary-text border-line-primary text-xs font-semibold">
                Task: {project.task_type.replace(/_/g, ' ')}
              </Badge>
            </div>
            <p className="text-xs text-muted-foreground max-w-2xl">
              {project.description || 'Project-centric AI workspace for data collection, filtering, and annotation.'}
            </p>
          </div>

          <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="default"
              onClick={() => {
                setJobQuery('')
                setShowJobModal(true)
              }}
              className="gap-1.5 text-xs shadow-xs"
            >
              <PlayIcon className="size-3.5 fill-current" /> Launch Collection Run
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => openPoolBatch()}
              disabled={poolEligibleCount === 0}
              className="gap-1.5 text-xs"
            >
              <PlusIcon className="size-3.5" /> Assign Batch ({poolEligibleCount})
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setVersionTag(`v1.${versions.length}`)
                setShowVersionModal(true)
              }}
              className="gap-1.5 text-xs"
            >
              <DatabaseIcon className="size-3.5" /> Freeze Version
            </Button>
          </div>
        </div>

        {/* 9 Integrated Project-Centric Workspace Tabs */}
        <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
          <TabsList className="mb-5 grid w-full grid-cols-2 min-[360px]:grid-cols-3 @[40rem]/project:grid-cols-5 @[60rem]/project:grid-cols-9 p-1 bg-muted/60">
            <TabsTrigger value="overview" className="flex items-center gap-1.5 py-2 text-xs">
              <LayersIcon className="size-3.5" /> Overview
            </TabsTrigger>
            <TabsTrigger value="sources" className="flex items-center gap-1.5 py-2 text-xs">
              <HardDriveIcon className="size-3.5" /> Sources
            </TabsTrigger>
            <TabsTrigger value="runs" className="flex items-center gap-1.5 py-2 text-xs">
              <PlayIcon className="size-3.5" /> Runs ({jobs.length})
            </TabsTrigger>
            <TabsTrigger value="ai_processing" className="flex items-center gap-1.5 py-2 text-xs">
              <SparklesIcon className="size-3.5" /> AI Config
            </TabsTrigger>
            <TabsTrigger value="annotation_review" className="flex items-center gap-1.5 py-2 text-xs">
              <UserCheckIcon className="size-3.5" /> Review ({reviews.length})
            </TabsTrigger>
            <TabsTrigger value="dataset" className="flex items-center gap-1.5 py-2 text-xs">
              <ImageIcon className="size-3.5" /> Dataset Pool{poolTotal === undefined ? '' : ` (${poolTotal})`}
            </TabsTrigger>
            <TabsTrigger value="manual_assignment" className="flex items-center gap-1.5 py-2 text-xs">
              <ClipboardCheckIcon className="size-3.5" /> Manual Assignment
            </TabsTrigger>
            <TabsTrigger value="versions" className="flex items-center gap-1.5 py-2 text-xs">
              <DatabaseIcon className="size-3.5" /> Versions ({versions.length})
            </TabsTrigger>
            <TabsTrigger value="settings" className="flex items-center gap-1.5 py-2 text-xs">
              <SettingsIcon className="size-3.5" /> Settings
            </TabsTrigger>
          </TabsList>

          {/* TAB 1: OVERVIEW */}
          <TabsContent value="overview" className="space-y-6">
            <div className="summary-grid gap-3 sm:gap-4">
              <Card className="p-4 space-y-1">
                <span className="text-xs text-muted-foreground font-medium">Collection Runs</span>
                <p className="text-2xl font-bold">{jobs.length}</p>
                <p className="text-[11px] text-muted-foreground">{stats?.active_jobs || 0} currently active</p>
              </Card>

              <Card className="p-4 space-y-1">
                <span className="text-xs text-muted-foreground font-medium">Curated Images</span>
                <p className="text-2xl font-bold text-green-text">{stats?.total_curated || 0}</p>
                <div className="space-y-1 pt-1">
                  <div className="flex justify-between text-[11px]">
                    <span className="text-muted-foreground">Goal: {project.target_count}</span>
                    <span className="font-semibold">{collectionPct}%</span>
                  </div>
                  <Progress value={collectionPct} className="h-1.5" />
                </div>
              </Card>

              <Card className="p-4 space-y-1">
                <span className="text-xs text-muted-foreground font-medium">Annotation Batches</span>
                <p className="text-2xl font-bold text-primary-text">{assignments.length}</p>
                <p className="text-[11px] text-muted-foreground">{stats?.total_datasets || 0} datasets registered</p>
              </Card>

              <Card className="p-4 space-y-1">
                <span className="text-xs text-muted-foreground font-medium">Certified Annotations</span>
                <p className="text-2xl font-bold text-primary">{stats?.items_approved || 0}</p>
                <div className="space-y-1 pt-1">
                  <div className="flex justify-between text-[11px]">
                    <span className="text-muted-foreground">Cert. Progress</span>
                    <span className="font-semibold">{annotationPct}%</span>
                  </div>
                  <Progress value={annotationPct} className="h-1.5" />
                </div>
              </Card>
            </div>

            {/* Project & Annotator Image Distribution */}
            {assignmentOverview && assignmentOverview.projects.length > 0 && (
              <Card className="p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="font-semibold text-sm text-foreground">Image Distribution & Annotator Progress</h3>
                    <p className="text-xs text-muted-foreground">
                      Exclusive per-image allocation across annotators and batches.
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => openPoolBatch()}
                    disabled={poolEligibleCount === 0}
                    className="gap-1.5 text-xs"
                  >
                    <PlusIcon className="size-3.5" /> Assign Batch ({poolEligibleCount} available)
                  </Button>
                </div>

                {(() => {
                  const p = assignmentOverview.projects[0]
                  return (
                    <div className="grid grid-cols-2 gap-2 text-center text-xs @[34rem]/project:grid-cols-5 @[74rem]/project:grid-cols-10">
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Pool Images</div><div className="font-bold">{poolTotal ?? '—'}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Assigned</div><div className="font-bold">{poolAssignedCount ?? '—'}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Available</div><div className="font-bold text-primary-text">{eligibilitySummary?.eligible_assets ?? '—'}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Unavailable</div><div className="font-bold">{poolUnavailableCount ?? '—'}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Annotators</div><div className="font-bold">{p.annotators_count}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Batches</div><div className="font-bold">{p.batches_count}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Batch Completed</div><div className="font-bold">{p.completed_images}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Awaiting Review</div><div className="font-bold text-amber-600">{p.pending_review_images}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Accepted</div><div className="font-bold text-emerald-600">{p.accepted_images}</div></div>
                      <div className="rounded border p-2"><div className="text-[10px] text-muted-foreground">Rejected</div><div className="font-bold text-destructive">{p.rejected_images}</div></div>
                    </div>
                  )
                })()}

                {assignmentOverview.annotators.length > 0 && (
                  <TableScroll className="border rounded-md">
        <table className="w-full text-xs">
                      <thead className="bg-muted/50 text-muted-foreground">
                        <tr>
                          <th className="p-2 text-left">Annotator</th>
                          <th className="p-2 text-right">Assigned Images</th>
                          <th className="p-2 text-right">Assignments</th>
                          <th className="p-2 text-left">Images by Assignment</th>
                          <th className="p-2 text-right">Completed</th>
                          <th className="p-2 text-right">Awaiting Review</th>
                          <th className="p-2 text-right">Accepted</th>
                          <th className="p-2 text-right">Rejected</th>
                          <th className="p-2 text-right">Remaining</th>
                        </tr>
                      </thead>
                      <tbody>
                        {assignmentOverview.annotators.map((ann) => (
                          <tr key={ann.annotator_id} className="border-t">
                            <td className="p-2 font-medium">{ann.annotator_username}</td>
                            <td className="p-2 text-right font-mono">{ann.total_assigned}</td>
                            <td className="p-2 text-right font-mono">{ann.batches_count}</td>
                            <td className="p-2 text-[11px] text-muted-foreground">
                              <ul className="flex flex-wrap gap-x-3 gap-y-1">
                                {ann.batches.map((batch) => (
                                  <li key={batch.assignment_id} className="whitespace-nowrap">
                                    <strong className="font-bold text-foreground">#{batch.assignment_id}</strong>{' '}
                                    ({batch.image_count} {batch.image_count === 1 ? 'image' : 'images'})
                                  </li>
                                ))}
                              </ul>
                            </td>
                            <td className="p-2 text-right font-mono">{ann.completed}</td>
                            <td className="p-2 text-right font-mono text-amber-600">{ann.pending_review}</td>
                            <td className="p-2 text-right font-mono text-emerald-600">{ann.accepted}</td>
                            <td className="p-2 text-right font-mono text-destructive">{ann.rejected}</td>
                            <td className="p-2 text-right font-mono">{ann.remaining_work}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </TableScroll>
                )}
              </Card>
            )}

            {/* Task-Based Output Contract Card */}
            <Card className="p-5 border-line-primary bg-primary-lightest/40 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <SparklesIcon className="size-4 text-primary-text" />
                  <h3 className="font-semibold text-sm text-foreground">Task-Based Output Contract (Single Source of Truth)</h3>
                </div>
                <Badge variant="outline" className="font-mono text-xs">Strict Mode Active</Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                Data sourcing runs and SAM 3.1 inference follow this project's output contract.
              </p>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs pt-1">
                <div className="p-3 bg-background rounded-lg border space-y-1">
                  <span className="text-[11px] text-muted-foreground uppercase font-bold">Selected Task</span>
                  <p className="font-semibold text-foreground text-sm">{project.task_type.replace(/_/g, ' ')}</p>
                </div>
                <div className="p-3 bg-background rounded-lg border space-y-1">
                  <span className="text-[11px] text-muted-foreground uppercase font-bold">Required Output</span>
                  <p className="font-semibold text-primary-text text-sm">{taskInfo.output}</p>
                </div>
                <div className="p-3 bg-background rounded-lg border space-y-1">
                  <span className="text-[11px] text-muted-foreground uppercase font-bold">Canonical Storage Format</span>
                  <p className="font-semibold text-foreground text-sm">{taskInfo.format}</p>
                </div>
              </div>
            </Card>

            {/* Storage & Taxonomy Details */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Card className="p-5 space-y-3">
                <h3 className="font-semibold text-sm flex items-center gap-2">
                  <HardDriveIcon className="size-4 text-primary" /> Project Storage Destination
                </h3>
                <div className="space-y-2 text-xs">
                  <div className="flex justify-between gap-3 py-1 border-b">
                    <span className="text-muted-foreground">Storage Type:</span>
                    <span className="font-semibold uppercase">{project.storage_destination || 'NAS'}</span>
                  </div>
                  <div className="flex justify-between gap-3 py-1 border-b">
                    <span className="text-muted-foreground">Ingestion Folder:</span>
                    <span className="min-w-0 wrap-anywhere text-right font-mono font-semibold text-foreground">{project.nas_path || '/ai_data_collection/test'}</span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-muted-foreground">Status:</span>
                    <Badge variant="secondary" className="text-[10px]">Auto-Provisioned & Verified</Badge>
                  </div>
                </div>
              </Card>

              <Card className="p-5 space-y-3">
                <h3 className="font-semibold text-sm flex items-center gap-2">
                  <DatabaseIcon className="size-4 text-primary" /> Label Taxonomy ({taxonomyList.length || project.target_labels?.length || 0} classes)
                </h3>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {taxonomyList.length > 0 ? (
                    taxonomyList.map((t) => (
                      <Badge key={t.name} variant="secondary" className="text-xs px-2 py-0.5">
                        <span className="font-mono text-[10px] mr-1 opacity-70">#{t.id}</span>
                        {t.name}
                        {t.synonyms && t.synonyms.length > 0 && (
                          <span className="text-[10px] text-muted-foreground ml-1">({t.synonyms.join(', ')})</span>
                        )}
                      </Badge>
                    ))
                  ) : (
                    (project.target_labels || []).map((lbl) => (
                      <Badge key={lbl} variant="secondary" className="text-xs">
                        {lbl}
                      </Badge>
                    ))
                  )}
                </div>
              </Card>
            </div>
          </TabsContent>

          {/* TAB 2: DATA SOURCES */}
          <TabsContent value="sources" className="space-y-4">
            <Card className="p-5 space-y-3 border-line-primary bg-primary-lightest/40">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <SparklesIcon className="size-4 text-primary-text" />
                  <h3 className="font-semibold text-sm">Automated Data Sourcing Pipeline</h3>
                </div>
                <div className="flex items-center gap-2">
                  {!useAutoSources && (
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 text-xs"
                      onClick={() => {
                        setUseAutoSources(true)
                        setJobSources([])
                      }}
                    >
                      Switch to Auto Mode
                    </Button>
                  )}
                  <Badge className="bg-primary-lightest text-primary-text border-line-primary">
                    {useAutoSources ? 'Active Mode: AUTO' : `Active Mode: ${jobSources.join(', ').toUpperCase()}`}
                  </Badge>
                </div>
              </div>
              <p className="text-xs text-muted-foreground">
                {useAutoSources
                  ? 'In Auto mode, collection runs automatically discover, verify relevance, deduplicate, and balance data extraction across public benchmarks, ML platforms, and web sources. Click NAS Network Share below to ingest existing images or videos from a specific NAS folder.'
                  : `Manual source mode active (${jobSources.join(', ')}). Public/web auto-selection is disabled for the next Collection Run.`}
              </p>
            </Card>

            <div className="space-y-4">
              {CONNECTOR_GROUPS.map((grp) => (
                <div key={grp.category} className="space-y-2">
                  <h4 className="text-xs font-bold text-muted-foreground uppercase tracking-wider">{grp.category}</h4>
                  <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,10rem),1fr))] gap-3">
                    {grp.items.map((item) => {
                      const isNas = item.id === 'nas_share'
                      const isNasSelected = isNas && !useAutoSources && jobSources.includes('nas_share')
                      return (
                        <Card
                          key={item.id}
                          onClick={
                            isNas
                              ? () => {
                                  setUseAutoSources(false)
                                  setJobSources(['nas_share'])
                                  if (nasBrowserFolders.length === 0) {
                                    void loadNasSourceFolders(nasSourceFolder || '')
                                  }
                                }
                              : undefined
                          }
                          className={`p-3.5 space-y-1.5 bg-card/50 ${
                            isNas ? 'cursor-pointer transition-colors hover:border-primary' : ''
                          } ${isNasSelected ? 'border-primary ring-1 ring-primary bg-primary-lightest/30' : ''}`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-3">
                            <span className="font-semibold text-xs text-foreground">{item.name}</span>
                            <span className="size-2 rounded-full bg-green" title="Online" />
                          </div>
                          <p className="text-[11px] text-muted-foreground line-clamp-2">{item.desc}</p>
                        </Card>
                      )
                    })}
                  </div>
                </div>
              ))}
            </div>

            {!useAutoSources && jobSources.includes('nas_share') && (
              <Card className="p-5 space-y-3 border-primary/50">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h4 className="text-sm font-semibold">NAS Source Directory</h4>
                    <p className="text-xs text-muted-foreground">
                      Choose a folder and the media to import into this project.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={nasBrowserLoading || !nasBrowserPath}
                      onClick={() => {
                        const parent = nasBrowserPath.split('/').slice(0, -1).join('/')
                        void loadNasSourceFolders(parent)
                      }}
                    >
                      Up
                    </Button>
                    <Button
                      size="sm"
                      title={`Scan /${nasBrowserPath || '(NAS Root)'}`}
                      onClick={() => {
                        setNasSourceFolder(nasBrowserPath)
                        setShowJobModal(true)
                      }}
                    >
                      Use "{nasBrowserPath ? nasBrowserPath.split('/').pop() : 'NAS Root'}" &amp; Launch
                    </Button>
                  </div>
                </div>

                <Tabs value={nasMediaType} onValueChange={(value) => setNasMediaType(value as 'images' | 'videos')}>
                  <TabsList aria-label="NAS media type">
                    <TabsTrigger value="images">Images</TabsTrigger>
                    <TabsTrigger value="videos">Videos</TabsTrigger>
                  </TabsList>
                  <TabsContent value="images" className="text-xs text-muted-foreground">
                    Searches this folder and its subfolders for images and matching labels. Only images without a matching label go through auto-annotation.
                  </TabsContent>

                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="text-muted-foreground">Current Path:</span>
                    <code className="min-w-0 max-w-full rounded bg-muted px-2 py-0.5 font-mono wrap-anywhere">
                      /{nasBrowserPath || '(NAS Root)'}
                    </code>
                    {nasSourceFolder && (
                      <Badge variant="secondary" className="font-mono text-[11px]">
                        Selected: /{nasSourceFolder}
                      </Badge>
                    )}
                  </div>

                  {nasBrowserFolders.length > 0 && (
                    <div className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                      <strong>Subfolders present ({nasBrowserFolders.length}):</strong> Launching from{' '}
                      <code className="font-mono">/{nasBrowserPath || '(NAS Root)'}</code> will recursively scan{' '}
                      <strong>all</strong> subfolders ({nasBrowserFolders.slice(0, 4).join(', ')}
                      {nasBrowserFolders.length > 4 ? ', ...' : ''}). Click a specific subfolder below if you only want to
                      process that folder.
                    </div>
                  )}
                  <TabsContent value="videos" className="space-y-3">
                    <div className="rounded-md border border-border/60 bg-muted/20 p-3">
                      <div className="space-y-1">
                        <label htmlFor="nas-video-fps" className="text-xs font-medium text-foreground">
                          Video Frame Extraction Rate (FPS)
                        </label>
                        <input
                          id="nas-video-fps"
                          type="number"
                          step="0.1"
                          min="0.05"
                          max="60"
                          value={nasVideoFps}
                          onChange={(e) => setNasVideoFps(e.target.value)}
                          className="w-full rounded-md border border-input bg-background px-2.5 py-1.5 text-xs"
                          placeholder={String(DEFAULT_NAS_VIDEO_FPS)}
                        />
                        <p className="text-[11px] text-muted-foreground">
                          1 = 1 frame/sec, 0.5 = 1 frame every 2s, 2 = 2 frames/sec
                        </p>
                      </div>
                    </div>

                    <div className="rounded-md border border-border/60 bg-muted/10 p-3 space-y-2.5">
                      <label className="flex items-center gap-2 text-xs font-medium text-foreground cursor-pointer">
                        <input
                          type="checkbox"
                          checked={nasAdaptiveEnabled}
                          onChange={(e) => setNasAdaptiveEnabled(e.target.checked)}
                          className="rounded border-input"
                        />
                        Adaptive Frame Selection (skip unchanged video frames before SAM 3.1)
                      </label>
                      {nasAdaptiveEnabled && (
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 pt-1">
                          <div className="space-y-1">
                            <label className="text-[11px] font-medium text-muted-foreground">Compare Size</label>
                            <input
                              type="text"
                              value={nasCompareSize}
                              onChange={(e) => setNasCompareSize(e.target.value)}
                              className="w-full rounded-md border border-input bg-background px-2 py-1 text-xs"
                              placeholder="160x90"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="text-[11px] font-medium text-muted-foreground">Pixel Diff (1-255)</label>
                            <input
                              type="number"
                              min="1"
                              max="255"
                              value={nasPixelThreshold}
                              onChange={(e) => setNasPixelThreshold(e.target.value)}
                              className="w-full rounded-md border border-input bg-background px-2 py-1 text-xs"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="text-[11px] font-medium text-muted-foreground">Scene Change (0-1)</label>
                            <input
                              type="number"
                              step="0.005"
                              min="0"
                              max="1"
                              value={nasSceneThreshold}
                              onChange={(e) => setNasSceneThreshold(e.target.value)}
                              className="w-full rounded-md border border-input bg-background px-2 py-1 text-xs"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="text-[11px] font-medium text-muted-foreground">Max Interval (s)</label>
                            <input
                              type="number"
                              step="1"
                              min="0"
                              value={nasMaxIntervalSec}
                              onChange={(e) => setNasMaxIntervalSec(e.target.value)}
                              className="w-full rounded-md border border-input bg-background px-2 py-1 text-xs"
                              placeholder="Strict (none)"
                            />
                          </div>
                        </div>
                      )}
                    </div>
                  </TabsContent>
                </Tabs>

                {nasBrowserLoading ? (
                  <p className="text-xs text-muted-foreground py-3">Loading NAS folders...</p>
                ) : nasBrowserFolders.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-3">
                    No subfolders here. Click "Use This Folder & Launch" to scan files in /{nasBrowserPath || '(NAS Root)'}.
                  </p>
                ) : (
                  <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,9rem),1fr))] gap-2 max-h-[min(40dvh,14rem)] overflow-y-auto pt-1">
                    {nasBrowserFolders.map((folder) => {
                      const fullPath = nasBrowserPath ? `${nasBrowserPath}/${folder}` : folder
                      const selected = nasSourceFolder === fullPath
                      return (
                        <Button
                          key={fullPath}
                          size="sm"
                          variant={selected ? 'default' : 'outline'}
                          className="justify-start truncate font-mono text-xs"
                          onClick={() => {
                            setNasSourceFolder(fullPath)
                            void loadNasSourceFolders(fullPath)
                          }}
                        >
                          📁 {folder}
                        </Button>
                      )
                    })}
                  </div>
                )}
              </Card>
            )}
          </TabsContent>

          {/* TAB 3: COLLECTION RUNS */}
          <TabsContent value="runs" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold">Project Collection Runs</h3>
                <p className="text-xs text-muted-foreground">
                  Executed data collection jobs inheriting this project's task type and NAS destination.
                </p>
              </div>
              <Button
                size="sm"
                onClick={() => {
                  setJobQuery((project.target_labels || []).join(', ') || project.name)
                  setShowJobModal(true)
                }}
                className="gap-1.5 text-xs"
              >
                <PlusIcon className="size-3.5" /> Launch Collection Run
              </Button>
            </div>

            <Card className="overflow-hidden">
              <Table>
                <TableHeader>
                  <TableRow className="bg-muted/30">
                    <TableHead className="text-xs">Run Name</TableHead>
                    <TableHead className="text-xs">Concept Query</TableHead>
                    <TableHead className="text-xs">Status</TableHead>
                    <TableHead className="text-xs">Discovered</TableHead>
                    <TableHead className="text-xs">Downloaded</TableHead>
                    <TableHead className="text-xs">Accepted</TableHead>
                    <TableHead className="text-xs">Target</TableHead>
                    <TableHead className="text-xs text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {jobs.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={8} className="text-center py-8 text-xs text-muted-foreground">
                        No collection runs launched for this project yet.
                      </TableCell>
                    </TableRow>
                  ) : (
                    jobs.map((j) => (
                      <TableRow key={j.id} className="text-xs">
                        <TableCell className="font-semibold">
                          <Link
                            to={`/jobs/${j.id}?projectId=${project.id}`}
                            state={{ fromProjectId: project.id }}
                            className="text-primary hover:underline"
                          >
                            {j.name}
                          </Link>
                        </TableCell>
                        <TableCell className="font-mono">{j.query}</TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              j.status === 'COMPLETED'
                                ? 'default'
                                : j.status === 'RUNNING'
                                ? 'secondary'
                                : 'outline'
                            }
                            className="text-[10px]"
                          >
                            {j.status.replace('JobStatus.', '')}
                          </Badge>
                          {j.preparation_status && (
                            <Badge variant="outline" className="ml-1 text-[10px]">
                              {j.preparation_status === 'READY' ? 'In dataset pool'
                                : j.preparation_status === 'ERROR' ? 'Preparation failed' : 'Preparing dataset'}
                            </Badge>
                          )}
                        </TableCell>
                        <TableCell>{j.total_discovered}</TableCell>
                        <TableCell>{j.total_downloaded}</TableCell>
                        <TableCell className="font-bold text-green-text">{j.total_accepted}</TableCell>
                        <TableCell>{j.target_count}</TableCell>
                        <TableCell className="text-right space-x-1">
                          {j.status === 'RUNNING' && (
                            <Button
                              size="sm"
                              variant="ghost"
                              className="h-7 px-2 text-yellow-text"
                              onClick={() => handleJobAction(j.id, 'pause')}
                            >
                              <PauseIcon className="size-3" />
                            </Button>
                          )}
                          {j.status === 'PAUSED' && (
                            <Button
                              size="sm"
                              variant="ghost"
                              className="h-7 px-2 text-green-text"
                              onClick={() => handleJobAction(j.id, 'resume')}
                            >
                              <PlayIcon className="size-3" />
                            </Button>
                          )}
                          {j.preparation_status === 'ERROR' && (
                            <Button size="sm" variant="outline" className="h-7 text-[11px]" onClick={() => retryPreparation(j.id)}>
                              Retry Preparation
                            </Button>
                          )}
                          <Button asChild size="sm" variant="outline" className="h-7 text-[11px]">
                            <Link to={`/jobs/${j.id}/assets`}>Assets</Link>
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </Card>
          </TabsContent>

          {/* TAB 4: AI PROCESSING CONFIG */}
          <TabsContent value="ai_processing" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold">AI Inference & Filtering Pipeline Settings</h3>
                <p className="text-xs text-muted-foreground">
                  Configure SAM 3.1 proposal thresholds, mask fineness, and deduplication settings.
                </p>
              </div>
              <Button size="sm" onClick={handleSaveAiConfig} disabled={savingAiConfig} className="text-xs">
                {savingAiConfig ? 'Saving...' : 'Save AI Settings'}
              </Button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* SAM 3.1 Settings */}
              <Card className="p-5 space-y-4">
                <div className="flex items-center gap-2">
                  <SparklesIcon className="size-4 text-primary" />
                  <h4 className="font-semibold text-sm">Meta SAM 3 (SAM 3.1 Multiplex) Settings</h4>
                </div>
                <div className="space-y-3 text-xs">
                  <div className="space-y-1">
                    <div className="flex justify-between">
                      <Label className="text-xs">Detection Confidence Threshold</Label>
                      <span className="font-mono font-bold">
                        {sam3Confidence.toFixed(2)} ({Math.round(sam3Confidence * 100)}%)
                      </span>
                    </div>
                    <Input
                      type="range"
                      min="0.05"
                      max="0.95"
                      step="0.05"
                      value={sam3Confidence}
                      onChange={(e) => setSam3Confidence(parseFloat(e.target.value))}
                    />
                    <p className="text-[11px] text-muted-foreground">
                      Minimum model score required to accept candidate concept proposals.
                    </p>
                  </div>

                  <div className="space-y-1 pt-2">
                    <div className="flex justify-between">
                      <Label htmlFor="sam3-nms-iou" className="text-xs">Duplicate Suppression (NMS IoU)</Label>
                      <span className="font-mono font-bold">{sam3NmsIou === 0 ? 'Off' : sam3NmsIou.toFixed(2)}</span>
                    </div>
                    <Input id="sam3-nms-iou" type="range" min="0" max="1" step="0.05"
                      value={sam3NmsIou} onChange={(e) => setSam3NmsIou(Number(e.target.value))} />
                    <p className="text-[11px] text-muted-foreground">
                      Keeps the highest-scoring annotation when shapes of the same class overlap.
                      Lower thresholds remove more duplicates. Set to zero to disable.
                    </p>
                  </div>

                  <div className="space-y-1 pt-2">
                    <div className="flex justify-between">
                      <Label className="text-xs">Mask Binarization Threshold</Label>
                      <span className="font-mono font-bold">
                        {sam3MaskThreshold.toFixed(2)} ({Math.round(sam3MaskThreshold * 100)}%)
                      </span>
                    </div>
                    <Input
                      type="range"
                      min="0.10"
                      max="0.90"
                      step="0.05"
                      value={sam3MaskThreshold}
                      onChange={(e) => setSam3MaskThreshold(parseFloat(e.target.value))}
                    />
                    <p className="text-[11px] text-muted-foreground">
                      Probability threshold for polygon contour extraction and mask binarization.
                    </p>
                  </div>

                  <div
                    className="space-y-1 pt-2"
                    title="Adjust mask fineness: lower=finer, higher=coarser [Default: 0.001]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Label
                        htmlFor="sam3-mask-fineness-slider"
                        className="text-xs"
                        title="Adjust mask fineness: lower=finer, higher=coarser [Default: 0.001]"
                      >
                        Adjust mask fineness: lower=finer, higher=coarser
                      </Label>
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold">{sam3MaskFineness.toFixed(4)}</span>
                        {Math.abs(sam3MaskFineness - 0.001) > 1e-6 && (
                          <button
                            type="button"
                            onClick={() => setSam3MaskFineness(0.001)}
                            className="text-[10px] text-primary hover:underline"
                            title="Reset to default 0.001"
                          >
                            Reset
                          </button>
                        )}
                      </div>
                    </div>
                    <Input
                      id="sam3-mask-fineness-slider"
                      type="range"
                      min="0.0005"
                      max="0.0200"
                      step="0.0005"
                      value={sam3MaskFineness}
                      title="Adjust mask fineness: lower=finer, higher=coarser [Default: 0.001]"
                      onChange={(e) => setSam3MaskFineness(parseFloat(e.target.value))}
                    />
                    <p className="text-[11px] text-muted-foreground">
                      Controls SAM 3 polygon contour simplification. Lower values preserve finer boundary details; higher values produce smoother, coarser contours. Default: 0.001.
                    </p>
                  </div>
                </div>
              </Card>

              {/* Deduplication Settings */}
              <Card className="p-5 space-y-4">
                <div className="flex items-center gap-2">
                  <SlidersIcon className="size-4 text-primary" />
                  <h4 className="font-semibold text-sm">Deduplication Settings</h4>
                </div>
                <div className="space-y-3 text-xs">
                  <div className="space-y-1 pt-1">
                    <div className="flex justify-between">
                      <Label className="text-xs">Deduplication Similarity Threshold</Label>
                      <span className="font-mono font-bold">{dedupThreshold}</span>
                    </div>
                    <Input
                      type="range"
                      min="0.80"
                      max="0.99"
                      step="0.01"
                      value={dedupThreshold}
                      onChange={(e) => setDedupThreshold(parseFloat(e.target.value))}
                    />
                    <p className="text-[11px] text-muted-foreground">
                      Visual similarity cutoff used to filter out duplicate or near-duplicate images across jobs.
                    </p>
                  </div>
                </div>
              </Card>
            </div>
          </TabsContent>

          {/* TAB 5: ANNOTATION REVIEW */}
          <TabsContent value="annotation_review" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold">Assignments & Batch Review</h3>
                <p className="text-xs text-muted-foreground">
                  Track annotator batches, completion progress, and review submitted batches.
                </p>
              </div>
              <Button
                size="sm"
                onClick={() => openPoolBatch()}
                disabled={poolEligibleCount === 0}
                className="gap-1.5 text-xs"
              >
                <PlusIcon className="size-3.5" /> Assign Batch ({poolEligibleCount})
              </Button>
            </div>

            {(() => {
              const ovProj = assignmentOverview?.projects?.[0]
              const activeAssignments = assignments.filter((a) => a.status !== 'CANCELLED')
              const allocatedImgs = ovProj?.assigned_images ?? activeAssignments.reduce((acc, a) => acc + a.allocated_count, 0)
              const completedImgs = ovProj?.completed_images ?? activeAssignments.reduce((acc, a) => acc + a.completed_count, 0)
              const compPct = allocatedImgs > 0 ? Math.min(100, Math.round((completedImgs / allocatedImgs) * 100)) : 0
              return (
                <Card className="p-4">
                  <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
                    <div>
                      <span className="text-muted-foreground">Pool Images:</span>{' '}
                      <span className="font-bold text-foreground">{poolTotal ?? '—'}</span>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Available:</span>{' '}
                      <span className="font-bold text-primary-text">{eligibilitySummary?.eligible_assets ?? '—'}</span>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Assigned:</span>{' '}
                      <span className="font-bold text-amber-600">{poolAssignedCount ?? '—'}</span>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Unavailable:</span>{' '}
                      <span className="font-bold text-foreground">{poolUnavailableCount ?? '—'}</span>
                    </div>
                    <div className="flex min-w-0 flex-[1_1_15rem] items-center gap-2">
                      <span className="text-muted-foreground">Batch Completion ({completedImgs}/{allocatedImgs})</span>
                      <div className="flex-1 h-2 rounded-full bg-muted overflow-hidden">
                        <div
                          className="h-full bg-primary transition-all"
                          style={{ width: `${compPct}%` }}
                        />
                      </div>
                      <span className="font-mono font-semibold">{compPct}%</span>
                    </div>
                  </div>
                </Card>
              )
            })()}

            <Card className="overflow-hidden">
              <div className="px-4 py-3 border-b bg-muted/20 flex items-center justify-between">
                <h4 className="text-xs font-semibold text-foreground">
                  Assignments in this Project ({assignments.length})
                </h4>
              </div>
              {assignments.length === 0 ? (
                <div className="p-8 text-center text-xs text-muted-foreground">
                  No batches assigned yet. Click <strong>Assign Batch</strong> to allocate images to annotators.
                </div>
              ) : (
                <TableScroll>
        <table className="w-full text-xs">
                    <thead className="bg-muted/40 text-muted-foreground border-b">
                      <tr>
                        <th className="px-4 py-2.5 text-left font-medium">ID</th>
                        <th className="px-4 py-2.5 text-left font-medium">Directory Scope</th>
                        <th className="px-4 py-2.5 text-left font-medium">Annotator</th>
                        <th className="px-4 py-2.5 text-left font-medium">Allocated Images</th>
                        <th className="px-4 py-2.5 text-left font-medium">Progress</th>
                        <th className="px-4 py-2.5 text-left font-medium">Status</th>
                        <th className="px-4 py-2.5 text-left font-medium">Created</th>
                        <th className="px-4 py-2.5 text-right font-medium">Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {assignments.map((a) => {
                        const pct =
                          a.allocated_count > 0
                            ? Math.min(100, Math.round((a.completed_count / a.allocated_count) * 100))
                            : 0
                        const isSubmitted = ['SUBMITTED_FOR_REVIEW', 'COMPLETION_REQUESTED'].includes(a.status)
                        return (
                          <tr key={a.id} className="border-b last:border-0 hover:bg-muted/20">
                            <td className="px-4 py-2.5 font-mono text-muted-foreground">#{a.id}</td>
                            <td className="px-4 py-2.5 font-mono text-muted-foreground">/ (RECURSIVE)</td>
                            <td className="px-4 py-2.5 font-medium">{a.annotator_username || `User #${a.annotator_id}`}</td>
                            <td className="px-4 py-2.5">{a.allocated_count} images</td>
                            <td className="px-4 py-2.5 min-w-[160px]">
                              <div className="flex items-center justify-between text-[11px] mb-1">
                                <span className="font-mono">
                                  {a.completed_count} / {a.allocated_count}
                                </span>
                                <span className="font-mono font-semibold">{pct}%</span>
                              </div>
                              <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
                                <div
                                  className={`h-full transition-all ${
                                    pct === 100 ? 'bg-emerald-500' : 'bg-primary'
                                  }`}
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                            </td>
                            <td className="px-4 py-2.5">
                              <Badge
                                variant={
                                  a.status === 'COMPLETED'
                                    ? 'default'
                                    : isSubmitted
                                    ? 'secondary'
                                    : 'outline'
                                }
                                className="text-[10px]"
                              >
                                {a.status}
                              </Badge>
                            </td>
                            <td className="px-4 py-2.5 text-muted-foreground font-mono text-[11px]">
                              {new Date(a.created_at).toLocaleString()}
                            </td>
                            <td className="px-4 py-2.5 text-right space-x-1.5 whitespace-nowrap">
                              {isSubmitted && (
                                <>
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    className="h-7 px-2 text-xs text-emerald-600 border-emerald-500/40"
                                    onClick={async () => {
                                      try {
                                        await approveAssignmentCompletion(a.id)
                                        toast.success(`Batch #${a.id} approved!`)
                                        loadProjectData()
                                      } catch (err: any) {
                                        toast.error(err?.message || 'Failed to approve batch')
                                      }
                                    }}
                                  >
                                    Approve
                                  </Button>
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    className="h-7 px-2 text-xs text-destructive"
                                    onClick={async () => {
                                      const reason = prompt('Enter mandatory rejection reason & instructions:')
                                      if (reason === null) return
                                      if (!reason.trim()) {
                                        toast.error('Rejection comment is mandatory')
                                        return
                                      }
                                      try {
                                        await denyAssignmentCompletion(a.id, reason.trim())
                                        toast.success(`Batch #${a.id} returned to annotator for rework`)
                                        loadProjectData()
                                      } catch (err: any) {
                                        toast.error(err?.message || 'Failed to reject batch')
                                      }
                                    }}
                                  >
                                    Reject
                                  </Button>
                                </>
                              )}
                              <Button asChild size="sm" variant="outline" className="h-7 px-2.5 text-xs">
                                <Link to={`/annotation/assignments/${a.id}`}>View</Link>
                              </Button>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </TableScroll>
              )}
            </Card>
          </TabsContent>

          {/* TAB 6: DATASET ASSETS */}
          <TabsContent value="dataset" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold">Dataset Pool</h3>
                <p className="text-xs text-muted-foreground">Prepared images and labels from collection runs in this project.</p>
              </div>
              <Button size="sm" onClick={() => openPoolBatch(hasPoolFilters)} disabled={filteredEligibleCount === 0}>
                <PlusIcon className="mr-1.5 size-4" /> Assign Batch ({filteredEligibleCount} available)
              </Button>
            </div>
            <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-3">
              <div className="flex w-full min-w-0 items-center gap-2 sm:max-w-sm">
                <SearchIcon className="size-4 text-muted-foreground" />
                <Input
                  placeholder="Search assets by filename or ID..."
                  value={assetSearch}
                  onChange={(e) => {
                    setCurrentPage(1)
                    setAssetSearch(e.target.value)
                  }}
                  className="h-8 text-xs"
                />
              </div>

              <div className="flex items-center gap-2">
                <Select value={statusFilter} onValueChange={(value) => {
                  setCurrentPage(1)
                  setStatusFilter(value)
                }}>
                  <SelectTrigger className="h-8 text-xs w-[140px]">
                    <SelectValue placeholder="Status" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="ALL">All Statuses</SelectItem>
                    <SelectItem value="completed">Completed</SelectItem>
                    <SelectItem value="nas_verified">NAS Verified</SelectItem>
                    <SelectItem value="ready_for_upload">Ready Upload</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            {/* Asset Thumbnails Grid */}
            <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,9rem),1fr))] gap-3">
              {images.length === 0 && (
                <p className="col-span-full py-8 text-center text-xs text-muted-foreground">
                  {imageTotal ? 'No images on this page.' : 'No prepared images match the current filters.'}
                </p>
              )}
              {images.map((img) => (
                <div
                  key={img.asset_id}
                  onClick={() => setPreviewAsset(img)}
                  className="group relative aspect-square rounded-lg border bg-muted overflow-hidden cursor-pointer hover:ring-2 hover:ring-primary"
                >
                  <img
                    src={`/api/v1/curation/assets/${img.asset_id}/thumbnail?token=${token}`}
                    alt="Asset thumbnail"
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform"
                    loading="lazy"
                  />
                  {img.has_annotations && (
                    <div className="absolute top-1.5 right-1.5 bg-green text-txt-button-invert text-[9px] px-1.5 py-0.5 rounded font-medium shadow-sm">
                      {img.nas_annotation_issue ? 'Check NAS label'
                        : img.needs_annotation ? 'Needs labels'
                        : img.annotation_origin === 'nas' ? 'NAS labels'
                        : img.annotation_origin === 'sam3' ? 'AI draft' : 'Annotated'}
                    </div>
                  )}
                  <div className="absolute inset-x-0 bottom-0 p-1.5 bg-gradient-to-t from-black/80 to-transparent text-white text-[10px]">
                    <p className="truncate font-mono">{img.original_name || img.file_path.split('/').pop()}</p>
                  </div>
                </div>
              ))}
            </div>
            {imageTotal > pageSize && (
              <div className="flex items-center justify-end gap-2 text-xs">
                <Button size="sm" variant="outline" disabled={currentPage === 1} onClick={() => setCurrentPage(currentPage - 1)}>
                  Previous
                </Button>
                <span>Page {currentPage} of {Math.ceil(imageTotal / pageSize)}</span>
                <Button size="sm" variant="outline" disabled={currentPage * pageSize >= imageTotal} onClick={() => setCurrentPage(currentPage + 1)}>
                  Next
                </Button>
              </div>
            )}
          </TabsContent>

          {/* TAB 6B: MANUAL ASSIGNMENT */}
          <TabsContent value="manual_assignment" className="space-y-4">
            <ManualAssignmentPanel projectId={project.id} />
          </TabsContent>

          {/* TAB 7: DATASET VERSIONS */}
          <TabsContent value="versions" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold">Frozen Dataset Versions</h3>
                <p className="text-xs text-muted-foreground">
                  Immutable, reproducible dataset snapshots with complete manifests.
                </p>
              </div>
              <Button
                size="sm"
                onClick={() => {
                  setVersionTag(`v1.${versions.length}`)
                  setShowVersionModal(true)
                }}
                className="gap-1.5 text-xs"
              >
                <PlusIcon className="size-3.5" /> Freeze New Version
              </Button>
            </div>

            <Card className="overflow-hidden">
              <Table>
                <TableHeader>
                  <TableRow className="bg-muted/30">
                    <TableHead className="text-xs">Version Tag</TableHead>
                    <TableHead className="text-xs">Task Type</TableHead>
                    <TableHead className="text-xs">Total Images</TableHead>
                    <TableHead className="text-xs">Certified Annotations</TableHead>
                    <TableHead className="text-xs">Format</TableHead>
                    <TableHead className="text-xs">Created Date</TableHead>
                    <TableHead className="text-xs text-right">Manifest</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {versions.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={7} className="text-center py-8 text-xs text-muted-foreground">
                        No frozen dataset versions created yet. Click "Freeze New Version" to capture a release snapshot.
                      </TableCell>
                    </TableRow>
                  ) : (
                    versions.map((v) => (
                      <TableRow key={v.id} className="text-xs">
                        <TableCell className="font-bold font-mono">{v.version_tag}</TableCell>
                        <TableCell>{v.task_type}</TableCell>
                        <TableCell>{v.total_images}</TableCell>
                        <TableCell className="font-bold text-primary">{v.total_annotations}</TableCell>
                        <TableCell>
                          <Badge variant="outline" className="text-[10px]">{v.export_format}</Badge>
                        </TableCell>
                        <TableCell>{new Date(v.created_at).toLocaleDateString()}</TableCell>
                        <TableCell className="text-right">
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-7 text-xs"
                            onClick={() => setSelectedManifest(v.manifest)}
                          >
                            <EyeIcon className="size-3.5 mr-1" /> View
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </Card>
          </TabsContent>

          {/* TAB 8: SETTINGS */}
          <TabsContent value="settings" className="space-y-6">
            <Card className="p-5 space-y-4">
              <h3 className="font-semibold text-sm">General Project Settings</h3>
              <div className="space-y-3 max-w-lg text-xs">
                <div className="space-y-1">
                  <Label className="text-xs">Project Name</Label>
                  <Input value={settingsName} onChange={(e) => setSettingsName(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Project Target Curated Images Goal</Label>
                  <Input
                    type="number"
                    min={1}
                    value={settingsTargetCount}
                    onChange={(e) => setSettingsTargetCount(e.target.value)}
                    placeholder="e.g. 10, 50, 100, 1000"
                  />
                  <p className="text-[11px] text-muted-foreground">The overall curated images quota for this project workspace.</p>
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Description</Label>
                  <Textarea value={settingsDesc} onChange={(e) => setSettingsDesc(e.target.value)} rows={3} />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">NAS Storage Path</Label>
                  <Input value={settingsNasPath} onChange={(e) => setSettingsNasPath(e.target.value)} />
                </div>
                <Button size="sm" onClick={handleSaveSettings} disabled={savingSettings} className="text-xs">
                  {savingSettings ? 'Saving...' : 'Save Settings'}
                </Button>
              </div>
            </Card>

            {/* Label Taxonomy Editor */}
            <Card className="p-5 space-y-4">
              <h3 className="font-semibold text-sm">Label Taxonomy Management</h3>
              <div className="space-y-3 max-w-lg text-xs">
                <div className="flex gap-2">
                  <Input
                    placeholder="Class name (e.g. helmet)"
                    value={newClassName}
                    onChange={(e) => setNewClassName(e.target.value)}
                    className="h-8 text-xs"
                  />
                  <Input
                    placeholder="Synonyms (comma separated)"
                    value={newClassSynonyms}
                    onChange={(e) => setNewClassSynonyms(e.target.value)}
                    className="h-8 text-xs"
                  />
                  <Button size="sm" onClick={handleAddTaxonomyClass} className="h-8 text-xs">
                    Add Class
                  </Button>
                </div>

                <div className="space-y-2 pt-2">
                  {taxonomyList.map((t, idx) => (
                    <div key={t.name} className="flex items-center justify-between p-2 rounded-md border text-xs">
                      <div>
                        <span className="font-bold mr-2">#{t.id} {t.name}</span>
                        {t.synonyms && t.synonyms.length > 0 && (
                          <span className="text-muted-foreground text-[11px]">({t.synonyms.join(', ')})</span>
                        )}
                      </div>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-6 w-6 p-0 text-destructive"
                        onClick={() => handleRemoveTaxonomyClass(idx)}
                      >
                        <Trash2Icon className="size-3.5" />
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            </Card>

            {/* Danger Zone */}
            <Card className="p-5 border-line-red space-y-3 bg-red-lightest">
              <h3 className="font-semibold text-sm text-red-text">Danger Zone</h3>
              <p className="text-xs text-muted-foreground">
                Permanently delete this project, collection jobs, predictions, and datasets.
              </p>
              <Button size="sm" variant="destructive" onClick={() => setShowDeleteModal(true)} className="text-xs">
                Delete Project
              </Button>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      {/* Collect Data Modal */}
      <Dialog open={showJobModal} onOpenChange={setShowJobModal}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle className="text-base font-semibold">Launch Collection Run</DialogTitle>
            <DialogDescription className="text-xs">
              {!useAutoSources && jobSources.includes('nas_share')
                ? `Import ${nasMediaType} from /${nasSourceFolder} into this project’s dataset pool.`
                : 'Collect data using this project’s labels, filtering settings, and storage destination.'}
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleCreateJob} className="space-y-4 pt-1">
            {/* Automatic Project Taxonomy Summary */}
            <div className="p-3.5 rounded-xl border bg-muted/20 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="text-xs font-semibold flex items-center gap-1.5 text-foreground">
                  <DatabaseIcon className="size-3.5 text-primary" /> Inherited Project Taxonomy ({taxonomyList.length || project.target_labels?.length || 1} classes)
                </span>
                <Badge variant="outline" className="text-[10px] text-green-text bg-green-lightest border-line-green">
                  Auto-Loaded
                </Badge>
              </div>

              {taxonomyList.length > 0 ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                  {taxonomyList.map((t) => (
                    <div key={t.name} className="p-2.5 rounded-lg border bg-card space-y-1 shadow-2xs">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <span className="font-semibold text-foreground flex items-center gap-1.5">
                          <span className="size-2 rounded-full bg-primary shrink-0" />
                          {t.name}
                        </span>
                        <span className="font-mono text-[10px] text-muted-foreground">ID: #{t.id}</span>
                      </div>
                      {t.synonyms && t.synonyms.length > 0 && (
                        <p className="text-[11px] text-muted-foreground truncate">
                          <strong>Synonyms:</strong> {t.synonyms.join(', ')}
                        </p>
                      )}
                      {t.prompts && t.prompts.length > 0 && (
                        <p className="text-[11px] text-muted-foreground truncate">
                          <strong>Search Prompts:</strong> {t.prompts.join(', ')}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {(project.target_labels || [project.name]).map((lbl) => (
                    <Badge key={lbl} variant="secondary" className="text-xs font-medium px-2 py-0.5">
                      {lbl}
                    </Badge>
                  ))}
                </div>
              )}
            </div>

            {/* Optional Search Query Override */}
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <Label className="text-xs font-medium">Search Query Override (Optional)</Label>
                <span className="text-[10px] text-muted-foreground">Default: Project Taxonomy Prompts</span>
              </div>
              <Input
                placeholder={`Leave blank to use project taxonomy: "${(project.target_labels || []).join(', ') || project.name}"`}
                value={jobQuery}
                onChange={(e) => setJobQuery(e.target.value)}
                className="h-9 text-xs"
              />
              <p className="text-[11px] text-muted-foreground">
                Optional: Enter a specific search query only if you want to override the default project taxonomy prompts for this specific run.
              </p>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs font-medium">Target Curated Images Count (Optional)</Label>
              <Input
                type="text"
                inputMode="numeric"
                placeholder={project?.target_count ? `Leave blank for project goal (${project.target_count})` : "Enter any number, e.g. 50"}
                value={jobTarget}
                onChange={(e) => setJobTarget(e.target.value)}
                className="h-9 text-xs max-w-[240px]"
              />
              <p className="text-[11px] text-muted-foreground">
                Enter any number you want to collect, or leave blank to inherit project goal ({project?.target_count || 100}).
              </p>
              {jobTarget && !isNaN(parseInt(jobTarget, 10)) && parseInt(jobTarget, 10) !== project?.target_count && (
                <div className="flex items-center space-x-2 pt-1">
                  <input
                    type="checkbox"
                    id="sync-goal-checkbox"
                    checked={syncProjectGoal}
                    onChange={(e) => setSyncProjectGoal(e.target.checked)}
                    className="rounded border-line-subtle text-primary focus:ring-ring-primary h-3.5 w-3.5 cursor-pointer"
                  />
                  <Label htmlFor="sync-goal-checkbox" className="text-xs cursor-pointer font-normal text-muted-foreground">
                    Also update Project Goal to {jobTarget} images (currently {project?.target_count || 100})
                  </Label>
                </div>
              )}
            </div>

            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <Label className="text-xs font-medium">Data Sourcing Mode *</Label>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant={useAutoSources ? "default" : "outline"}
                    size="sm"
                    className="h-7 text-xs px-2.5 font-medium"
                    onClick={() => {
                      setUseAutoSources(true)
                      setJobSources([])
                    }}
                  >
                    Auto (Recommended)
                  </Button>
                  <Button
                    type="button"
                    variant={!useAutoSources ? "default" : "outline"}
                    size="sm"
                    className="h-7 text-xs px-2.5 font-medium"
                    onClick={() => setUseAutoSources(false)}
                  >
                    Custom Connectors ({jobSources.length})
                  </Button>
                </div>
              </div>

              {useAutoSources ? (
                <div className="p-3 border rounded-lg bg-primary/5 border-primary/20 space-y-1 text-xs">
                  <span className="font-semibold text-primary">⚡ Auto Sourcing Pipeline Active</span>
                  <p className="text-[11px] text-muted-foreground">
                    Automatically orchestrates discovery and downloading across all available data connectors.
                  </p>
                </div>
              ) : (
                <div className="space-y-3 border rounded-lg p-3 bg-muted/20">
                  {CONNECTOR_GROUPS.map((grp) => (
                    <div key={grp.category} className="space-y-1.5">
                      <span className="text-[11px] font-bold text-muted-foreground uppercase">{grp.category}</span>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {grp.items.map((item) => {
                          const isChecked = jobSources.includes(item.id)
                          return (
                            <label
                              key={item.id}
                              className={`flex items-start gap-2 p-2 rounded border cursor-pointer text-xs ${
                                isChecked ? 'bg-primary/5 border-primary ring-1 ring-primary' : 'bg-background'
                              }`}
                            >
                              <input
                                type="checkbox"
                                checked={isChecked}
                                onChange={(e) => {
                                  if (e.target.checked && item.id === 'nas_share') {
                                    setJobSources(['nas_share'])
                                    setShowJobModal(false)
                                    setActiveTab('sources')
                                    void loadNasSourceFolders(nasSourceFolder)
                                  } else if (e.target.checked) {
                                    setJobSources([...jobSources.filter((source) => source !== 'nas_share'), item.id])
                                  } else {
                                    setJobSources(jobSources.filter((source) => source !== item.id))
                                  }
                                }}
                                className="mt-0.5"
                              />
                              <div>
                                <span className="font-semibold block">{item.name}</span>
                                <span className="text-[10px] text-muted-foreground line-clamp-1">{item.desc}</span>
                              </div>
                            </label>
                          )
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Advanced Options for Run Sources */}
              <div className="pt-2">
                <ProjectSourcesAdvancedSection
                  activeSources={jobSources}
                  config={jobAdvancedConfig}
                  onChange={setJobAdvancedConfig}
                  defaultOpen={false}
                />
              </div>
            </div>

            <DialogFooter className="pt-2">
              <Button type="button" variant="outline" size="sm" onClick={() => setShowJobModal(false)}>
                Cancel
              </Button>
              <Button type="submit" size="sm" disabled={submittingJob}>
                {submittingJob ? 'Starting Collection...' : 'Launch Collection Run'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Freeze Dataset Version Modal */}
      <Dialog open={showVersionModal} onOpenChange={setShowVersionModal}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="text-base font-semibold">Freeze Dataset Version</DialogTitle>
            <DialogDescription className="text-xs">
              Creates an immutable snapshot of all currently curated images and certified annotations.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleCreateVersion} className="space-y-3 pt-2 text-xs">
            <div className="space-y-1">
              <Label className="text-xs font-medium">Version Tag *</Label>
              <Input
                placeholder="e.g. v1.0, 2026.11.v1"
                value={versionTag}
                onChange={(e) => setVersionTag(e.target.value)}
                required
                className="h-8 text-xs font-mono font-bold"
              />
            </div>

            <div className="space-y-1">
              <Label className="text-xs font-medium">Export Format</Label>
              <Select value={versionFormat} onValueChange={setVersionFormat}>
                <SelectTrigger className="h-8 text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="YOLO">YOLO Format</SelectItem>
                  <SelectItem value="COCO">COCO JSON</SelectItem>
                  <SelectItem value="VOC">Pascal VOC XML</SelectItem>
                  <SelectItem value="LABELME">LabelMe / X-AnyLabeling</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1">
              <Label className="text-xs font-medium">Version Notes / Description</Label>
              <Textarea
                placeholder="Optional notes describing changes or quality in this release..."
                value={versionDesc}
                onChange={(e) => setVersionDesc(e.target.value)}
                rows={2}
                className="text-xs"
              />
            </div>

            <DialogFooter className="pt-2">
              <Button type="button" variant="outline" size="sm" onClick={() => setShowVersionModal(false)}>
                Cancel
              </Button>
              <Button type="submit" size="sm" disabled={submittingVersion || !versionTag.trim()}>
                {submittingVersion ? 'Freezing...' : 'Freeze Version'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Manifest Viewer Dialog */}
      <Dialog open={Boolean(selectedManifest)} onOpenChange={() => setSelectedManifest(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle className="text-sm font-semibold">Dataset Version Manifest</DialogTitle>
          </DialogHeader>
          <pre className="p-3 bg-muted rounded-md text-[11px] font-mono overflow-x-auto">
            {JSON.stringify(selectedManifest, null, 2)}
          </pre>
        </DialogContent>
      </Dialog>

      {/* Assign Batch Modal */}
      <Dialog open={showBatchModal} onOpenChange={setShowBatchModal}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="text-base font-semibold">Assign Batch</DialogTitle>
            <DialogDescription className="text-xs">
              {batchUsesFilters ? 'Available images matching pool filters' : 'Available images in this project'}{' '}
              <strong className="text-foreground">{totalEligibleCount}</strong>
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleCreateDynamicBatches} className="space-y-3 pt-2 text-xs">
            {batchFormError && (
              <div className="rounded-md border border-destructive/40 bg-destructive/10 p-2.5 text-xs text-destructive">
                {batchFormError}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label className="text-xs">Total Number of Images</Label>
                <Input
                  type="number"
                  min={1}
                  max={Math.max(1, totalEligibleCount)}
                  value={maxImagesToBatch}
                  onChange={(e) => {
                    setBatchFormError(null)
                    setMaxImagesToBatch(parseInt(e.target.value, 10) || 0)
                  }}
                  className="h-8 text-xs font-mono font-bold"
                />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Batch Size (Images Per Batch)</Label>
                <Input
                  type="number"
                  min={1}
                  max={Math.max(1, maxImagesToBatch || totalEligibleCount)}
                  value={imagesPerBatch}
                  onChange={(e) => {
                    setBatchFormError(null)
                    setImagesPerBatch(parseInt(e.target.value, 10) || 0)
                  }}
                  className="h-8 text-xs font-mono font-bold"
                />
              </div>
            </div>

            <div className="space-y-1">
              <Label className="text-xs">Select Annotator</Label>
              <Select
                value={selectedUser === 'unassigned' ? '' : String(selectedUser)}
                onValueChange={(val) => {
                  setBatchFormError(null)
                  setSelectedUser(val ? parseInt(val, 10) : 'unassigned')
                }}
              >
                <SelectTrigger className="h-8 text-xs">
                  <SelectValue placeholder="-- Select an Annotator --" />
                </SelectTrigger>
                <SelectContent>
                  {users
                    .filter((u) => u.is_active && u.role === 'ANNOTATOR')
                    .map((u) => (
                      <SelectItem key={u.id} value={String(u.id)}>
                        {u.username} ({u.role})
                      </SelectItem>
                    ))}
                </SelectContent>
              </Select>
            </div>

            <p className="rounded-md border bg-muted/30 p-2.5 text-[11px]">
              Assign <strong>{effectiveBatchTotal}</strong> of <strong>{totalEligibleCount}</strong> available images in
              batches of up to <strong>{imagesPerBatch}</strong>.
            </p>

            <DialogFooter className="pt-2">
              <Button type="button" variant="outline" size="sm" onClick={() => setShowBatchModal(false)}>
                Cancel
              </Button>
              <Button type="submit" size="sm" disabled={submittingBatches || totalEligibleCount === 0}>
                {submittingBatches ? 'Assigning Batches...' : 'Assign Batch'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Asset Preview Modal */}
      <Dialog open={Boolean(previewAsset)} onOpenChange={(open) => !open && setPreviewAsset(null)}>
        <DialogContent className="max-w-3xl">
          <DialogHeader className="min-w-0 pr-8">
            <DialogTitle
              className="text-sm font-semibold truncate"
              title={previewAsset?.file_path || 'Asset Inspector'}
            >
              {previewAsset?.file_path || 'Asset Inspector'}
            </DialogTitle>
          </DialogHeader>
          {previewAsset && (
            <div className="space-y-3 min-w-0">
              <div className="rounded-lg border bg-black flex items-center justify-center h-[min(46dvh,26.25rem)] w-full overflow-hidden">
                <img
                  src={previewAsset.thumbnail_url || `/api/v1/handoff/assets/${previewAsset.asset_id}/file`}
                  alt=""
                  className="max-h-full max-w-full object-contain"
                />
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs min-w-0">
                <div className="p-2 border rounded bg-bg-sunken min-w-0">
                  <span className="text-muted-foreground block text-[10px]">Source:</span>
                  <span className="font-semibold uppercase block truncate">{previewAsset.source_type}</span>
                </div>
                <div className="p-2 border rounded bg-bg-sunken min-w-0">
                  <span className="text-muted-foreground block text-[10px]">Dimensions:</span>
                  <span className="font-mono font-semibold block truncate">{previewAsset.width || '?'} x {previewAsset.height || '?'}</span>
                </div>
                <div className="p-2 border rounded bg-bg-sunken min-w-0">
                  <span className="text-muted-foreground block text-[10px]">Relevance:</span>
                  <span className="font-semibold text-green-text block truncate">
                    {previewAsset.relevance_score ? `${(previewAsset.relevance_score * 100).toFixed(0)}%` : 'Passed'}
                  </span>
                </div>
                <div className="p-2 border rounded bg-bg-sunken min-w-0">
                  <span className="text-muted-foreground block text-[10px]">Status:</span>
                  <Badge variant="outline" className="text-[10px] max-w-full truncate">{previewAsset.status}</Badge>
                </div>
                <div className="p-2 border rounded bg-bg-sunken min-w-0 col-span-2 sm:col-span-1">
                  <span className="text-muted-foreground block text-[10px]">Annotation:</span>
                  <Badge variant={previewAsset.has_annotations ? "default" : "secondary"} className="text-[10px] max-w-full truncate">
                    {previewAsset.nas_annotation_issue ? "Check NAS label"
                      : previewAsset.needs_annotation ? "Needs labels"
                      : previewAsset.has_annotations ? "Annotated" : "Pending"}
                  </Badge>
                </div>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button size="sm" onClick={() => setPreviewAsset(null)}>Close</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation Modal */}
      <Dialog open={showDeleteModal} onOpenChange={setShowDeleteModal}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="text-destructive font-semibold">Delete Project</DialogTitle>
            <DialogDescription className="text-xs">
              Are you sure you want to permanently delete "{project.name}"? This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" size="sm" onClick={() => setShowDeleteModal(false)}>
              Cancel
            </Button>
            <Button variant="destructive" size="sm" onClick={handleDeleteProject}>
              Confirm Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
