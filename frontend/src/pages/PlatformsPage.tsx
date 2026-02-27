import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import {
  Link2,
  RefreshCw,
  Trash2,
  CheckCircle2,
  XCircle,
  Clock,
  Loader2,
} from 'lucide-react'
import { platformsApi } from '../services/api'
import type { PlatformInfo, PlatformConnection } from '../types'

const platformIcons: Record<string, string> = {
  spotify: '🎵',
  imdb: '🎬',
  letterboxd: '🎞️',
  lastfm: '🎧',
  goodreads: '📚',
}

function PlatformCard({
  platform,
  connection,
  onConnect,
  onSync,
  onDisconnect,
  isConnecting,
  isSyncing,
}: {
  platform: PlatformInfo
  connection?: PlatformConnection
  onConnect: (profileUrl?: string) => void
  onSync: () => void
  onDisconnect: () => void
  isConnecting: boolean
  isSyncing: boolean
}) {
  const [profileUrl, setProfileUrl] = useState('')
  const [showUrlInput, setShowUrlInput] = useState(false)

  const isConnected = !!connection
  const isScrape = platform.auth_type === 'scrape'

  const handleConnect = () => {
    if (isScrape) {
      if (showUrlInput) {
        if (profileUrl) {
          onConnect(profileUrl)
          setShowUrlInput(false)
          setProfileUrl('')
        }
      } else {
        setShowUrlInput(true)
      }
    } else {
      onConnect()
    }
  }

  const getStatusIcon = () => {
    if (!connection) return null
    switch (connection.sync_status) {
      case 'completed':
        return <CheckCircle2 className="w-4 h-4 text-green-500" />
      case 'failed':
        return <XCircle className="w-4 h-4 text-red-500" />
      case 'syncing':
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />
      default:
        return <Clock className="w-4 h-4 text-yellow-500" />
    }
  }

  return (
    <div className="card">
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <span className="text-3xl">{platformIcons[platform.id] || '📱'}</span>
          <div>
            <h3 className="font-semibold text-gray-900">{platform.name}</h3>
            <p className="text-sm text-gray-500">{platform.description}</p>
          </div>
        </div>
        {isConnected && getStatusIcon()}
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {platform.media_types.map((type) => (
          <span
            key={type}
            className="px-2 py-1 text-xs bg-gray-100 text-gray-600 rounded-full capitalize"
          >
            {type.replace('_', ' ')}
          </span>
        ))}
      </div>

      {showUrlInput && !isConnected && (
        <div className="mt-4">
          <input
            type="url"
            value={profileUrl}
            onChange={(e) => setProfileUrl(e.target.value)}
            placeholder={`Enter your ${platform.name} profile URL`}
            className="input"
          />
        </div>
      )}

      {isConnected && connection.last_sync_at && (
        <p className="mt-4 text-xs text-gray-500">
          Last synced: {new Date(connection.last_sync_at).toLocaleString()}
        </p>
      )}

      {isConnected && connection.sync_error && (
        <p className="mt-2 text-xs text-red-500">{connection.sync_error}</p>
      )}

      <div className="mt-4 flex gap-2">
        {isConnected ? (
          <>
            <button
              onClick={onSync}
              disabled={isSyncing}
              className="btn-secondary flex-1"
            >
              {isSyncing ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : (
                <RefreshCw className="w-4 h-4 mr-2" />
              )}
              Sync
            </button>
            <button
              onClick={onDisconnect}
              className="btn-danger"
              title="Disconnect"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </>
        ) : (
          <button
            onClick={handleConnect}
            disabled={isConnecting || (showUrlInput && !profileUrl)}
            className="btn-primary flex-1"
          >
            {isConnecting ? (
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
            ) : (
              <Link2 className="w-4 h-4 mr-2" />
            )}
            {showUrlInput ? 'Submit' : 'Connect'}
          </button>
        )}
      </div>
    </div>
  )
}

export default function PlatformsPage() {
  const [searchParams] = useSearchParams()
  const queryClient = useQueryClient()
  const [connectingPlatform, setConnectingPlatform] = useState<string | null>(null)
  const [syncingPlatform, setSyncingPlatform] = useState<string | null>(null)

  const connectedNotice = searchParams.get('connected')

  const { data: platforms, isLoading: platformsLoading } = useQuery({
    queryKey: ['platforms'],
    queryFn: () => platformsApi.list().then((r) => r.data),
  })

  const { data: connections } = useQuery({
    queryKey: ['platforms-connected'],
    queryFn: () => platformsApi.listConnected().then((r) => r.data),
  })

  const connectMutation = useMutation({
    mutationFn: ({ platform, profileUrl }: { platform: string; profileUrl?: string }) =>
      platformsApi.connect(platform, profileUrl),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['platforms-connected'] })
      setConnectingPlatform(null)
    },
    onError: () => {
      setConnectingPlatform(null)
    },
  })

  const syncMutation = useMutation({
    mutationFn: (platform: string) => platformsApi.sync(platform),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['platforms-connected'] })
      queryClient.invalidateQueries({ queryKey: ['likes'] })
      queryClient.invalidateQueries({ queryKey: ['likes-stats'] })
      setSyncingPlatform(null)
    },
    onError: () => {
      setSyncingPlatform(null)
    },
  })

  const disconnectMutation = useMutation({
    mutationFn: (platform: string) => platformsApi.disconnect(platform),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['platforms-connected'] })
      queryClient.invalidateQueries({ queryKey: ['likes'] })
      queryClient.invalidateQueries({ queryKey: ['likes-stats'] })
    },
  })

  const getConnection = (platformId: string) =>
    connections?.find((c) => c.platform === platformId)

  const handleConnect = (platform: string, profileUrl?: string) => {
    const platformInfo = platforms?.find((p) => p.id === platform)
    if (platformInfo?.auth_type === 'oauth') {
      // OAuth flow - redirect
      window.location.href = `/api/v1/platforms/${platform}/connect`
    } else {
      // Scrape flow - API call
      setConnectingPlatform(platform)
      connectMutation.mutate({ platform, profileUrl })
    }
  }

  const handleSync = (platform: string) => {
    setSyncingPlatform(platform)
    syncMutation.mutate(platform)
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Platforms</h1>
        <p className="mt-1 text-gray-600">
          Connect your media platforms to import your likes
        </p>
      </div>

      {connectedNotice && (
        <div className="p-4 bg-green-50 border border-green-200 rounded-lg text-green-700">
          Successfully connected to {connectedNotice}! You can now sync your
          likes.
        </div>
      )}

      {platformsLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[1, 2, 3].map((i) => (
            <div key={i} className="card animate-pulse">
              <div className="h-12 bg-gray-200 rounded mb-4" />
              <div className="h-4 bg-gray-200 rounded w-3/4 mb-2" />
              <div className="h-4 bg-gray-200 rounded w-1/2" />
            </div>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {platforms?.map((platform) => (
            <PlatformCard
              key={platform.id}
              platform={platform}
              connection={getConnection(platform.id)}
              onConnect={(profileUrl) => handleConnect(platform.id, profileUrl)}
              onSync={() => handleSync(platform.id)}
              onDisconnect={() => disconnectMutation.mutate(platform.id)}
              isConnecting={connectingPlatform === platform.id}
              isSyncing={syncingPlatform === platform.id}
            />
          ))}
        </div>
      )}
    </div>
  )
}
