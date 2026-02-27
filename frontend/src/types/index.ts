export interface User {
  id: string
  email: string
  display_name: string | null
  avatar_url: string | null
  created_at: string
  last_login: string
}

export interface PlatformInfo {
  id: string
  name: string
  description: string
  auth_type: 'oauth' | 'scrape'
  media_types: string[]
  icon: string
}

export interface PlatformConnection {
  id: string
  platform: string
  external_user_id: string | null
  last_sync_at: string | null
  sync_status: 'pending' | 'syncing' | 'completed' | 'failed'
  sync_error: string | null
  created_at: string
}

export interface MediaItem {
  id: string
  media_type: 'movie' | 'song' | 'album' | 'tv_show' | 'book' | 'podcast' | 'game'
  title: string
  external_ids: Record<string, string>
  metadata: {
    year?: number
    artist?: string
    director?: string
    genre?: string[]
    image_url?: string
    [key: string]: unknown
  }
  created_at: string
}

export interface UserLike {
  id: string
  media_item: MediaItem
  source_platform: string
  liked_at: string | null
  imported_at: string
}

export interface LikesStats {
  total: number
  by_type: Record<string, number>
  by_platform: Record<string, number>
}

export interface Recommendation {
  id: string
  media_item: MediaItem
  score: number | null
  reasoning: string | null
  generated_at: string
  dismissed: boolean
  saved: boolean
}

export interface SyncStatus {
  platform: string
  status: 'pending' | 'syncing' | 'completed' | 'failed'
  last_sync_at: string | null
  items_synced: number
  error: string | null
}
