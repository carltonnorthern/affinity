import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Heart, Trash2 } from 'lucide-react'
import { likesApi } from '../services/api'

const mediaTypeLabels: Record<string, string> = {
  movie: 'Movies',
  tv_show: 'TV Shows',
  song: 'Songs',
  album: 'Albums',
  book: 'Books',
  podcast: 'Podcasts',
  game: 'Games',
}

export default function LikesPage() {
  const queryClient = useQueryClient()
  const [mediaTypeFilter, setMediaTypeFilter] = useState<string>('')
  const [platformFilter, setPlatformFilter] = useState<string>('')
  const [page, setPage] = useState(1)

  const { data: likes, isLoading } = useQuery({
    queryKey: ['likes', mediaTypeFilter, platformFilter, page],
    queryFn: () =>
      likesApi
        .list({
          media_type: mediaTypeFilter || undefined,
          platform: platformFilter || undefined,
          page,
        })
        .then((r) => r.data),
  })

  const { data: stats } = useQuery({
    queryKey: ['likes-stats'],
    queryFn: () => likesApi.stats().then((r) => r.data),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => likesApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['likes'] })
      queryClient.invalidateQueries({ queryKey: ['likes-stats'] })
    },
  })

  const mediaTypes = stats?.by_type ? Object.keys(stats.by_type) : []
  const platforms = stats?.by_platform ? Object.keys(stats.by_platform) : []

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Your Likes</h1>
          <p className="mt-1 text-gray-600">
            {stats?.total || 0} items from {platforms.length} platforms
          </p>
        </div>

        <div className="flex gap-2">
          <select
            value={mediaTypeFilter}
            onChange={(e) => {
              setMediaTypeFilter(e.target.value)
              setPage(1)
            }}
            className="input w-auto"
          >
            <option value="">All Types</option>
            {mediaTypes.map((type) => (
              <option key={type} value={type}>
                {mediaTypeLabels[type] || type}
              </option>
            ))}
          </select>

          <select
            value={platformFilter}
            onChange={(e) => {
              setPlatformFilter(e.target.value)
              setPage(1)
            }}
            className="input w-auto"
          >
            <option value="">All Platforms</option>
            {platforms.map((platform) => (
              <option key={platform} value={platform}>
                {platform.charAt(0).toUpperCase() + platform.slice(1)}
              </option>
            ))}
          </select>
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="card animate-pulse">
              <div className="flex items-center gap-4">
                <div className="w-16 h-16 bg-gray-200 rounded" />
                <div className="flex-1">
                  <div className="h-4 bg-gray-200 rounded w-1/3 mb-2" />
                  <div className="h-3 bg-gray-200 rounded w-1/4" />
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : likes && likes.length > 0 ? (
        <>
          <div className="space-y-4">
            {likes.map((like) => (
              <div key={like.id} className="card">
                <div className="flex items-center gap-4">
                  {like.media_item.metadata.image_url ? (
                    <img
                      src={like.media_item.metadata.image_url}
                      alt={like.media_item.title}
                      className="w-16 h-16 object-cover rounded"
                    />
                  ) : (
                    <div className="w-16 h-16 bg-gray-100 rounded flex items-center justify-center">
                      <Heart className="w-6 h-6 text-gray-400" />
                    </div>
                  )}
                  <div className="flex-1 min-w-0">
                    <h3 className="font-medium text-gray-900 truncate">
                      {like.media_item.title}
                    </h3>
                    <p className="text-sm text-gray-500">
                      {like.media_item.metadata.artist && (
                        <span>{like.media_item.metadata.artist} • </span>
                      )}
                      {like.media_item.metadata.year && (
                        <span>{like.media_item.metadata.year} • </span>
                      )}
                      <span className="capitalize">
                        {like.media_item.media_type.replace('_', ' ')}
                      </span>
                    </p>
                    <p className="text-xs text-gray-400 mt-1">
                      from {like.source_platform}
                      {like.liked_at && (
                        <> • liked {new Date(like.liked_at).toLocaleDateString()}</>
                      )}
                    </p>
                  </div>
                  <button
                    onClick={() => deleteMutation.mutate(like.id)}
                    className="p-2 text-gray-400 hover:text-red-500 transition-colors"
                    title="Remove from likes"
                  >
                    <Trash2 className="w-5 h-5" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Pagination */}
          <div className="flex justify-center gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
              className="btn-secondary"
            >
              Previous
            </button>
            <span className="px-4 py-2 text-gray-600">Page {page}</span>
            <button
              onClick={() => setPage((p) => p + 1)}
              disabled={likes.length < 50}
              className="btn-secondary"
            >
              Next
            </button>
          </div>
        </>
      ) : (
        <div className="card text-center py-12">
          <Heart className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No likes yet</h3>
          <p className="text-gray-500">
            Connect a platform and sync your likes to see them here
          </p>
        </div>
      )}
    </div>
  )
}
