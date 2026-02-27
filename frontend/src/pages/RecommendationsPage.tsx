import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  Sparkles,
  RefreshCw,
  X,
  Bookmark,
  ChevronDown,
  ChevronUp,
  Loader2,
} from 'lucide-react'
import { recommendationsApi, likesApi } from '../services/api'
import clsx from 'clsx'

const mediaTypeLabels: Record<string, string> = {
  movie: 'Movies',
  tv_show: 'TV Shows',
  song: 'Songs',
  album: 'Albums',
  book: 'Books',
  podcast: 'Podcasts',
  game: 'Games',
}

export default function RecommendationsPage() {
  const queryClient = useQueryClient()
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [selectedTypes, setSelectedTypes] = useState<string[]>([])

  const { data: recommendations, isLoading } = useQuery({
    queryKey: ['recommendations'],
    queryFn: () => recommendationsApi.list().then((r) => r.data),
  })

  const { data: stats } = useQuery({
    queryKey: ['likes-stats'],
    queryFn: () => likesApi.stats().then((r) => r.data),
  })

  const generateMutation = useMutation({
    mutationFn: () =>
      recommendationsApi.generate({
        media_types: selectedTypes.length > 0 ? selectedTypes : undefined,
        force_regenerate: true,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['recommendations'] })
    },
  })

  const dismissMutation = useMutation({
    mutationFn: (id: string) => recommendationsApi.dismiss(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['recommendations'] })
    },
  })

  const saveMutation = useMutation({
    mutationFn: (id: string) => recommendationsApi.save(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['recommendations'] })
    },
  })

  const availableTypes = stats?.by_type ? Object.keys(stats.by_type) : []

  const toggleType = (type: string) => {
    setSelectedTypes((prev) =>
      prev.includes(type) ? prev.filter((t) => t !== type) : [...prev, type]
    )
  }

  const activeRecommendations = recommendations?.filter((r) => !r.dismissed) || []
  const savedRecommendations = recommendations?.filter((r) => r.saved && !r.dismissed) || []

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Recommendations</h1>
          <p className="mt-1 text-gray-600">
            AI-powered recommendations based on your likes
          </p>
        </div>

        <button
          onClick={() => generateMutation.mutate()}
          disabled={generateMutation.isPending}
          className="btn-primary"
        >
          {generateMutation.isPending ? (
            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
          ) : (
            <RefreshCw className="w-4 h-4 mr-2" />
          )}
          Generate New
        </button>
      </div>

      {/* Media type filter */}
      {availableTypes.length > 0 && (
        <div className="flex flex-wrap gap-2">
          <span className="text-sm text-gray-600 py-1">Filter by type:</span>
          {availableTypes.map((type) => (
            <button
              key={type}
              onClick={() => toggleType(type)}
              className={clsx(
                'px-3 py-1 text-sm rounded-full transition-colors',
                selectedTypes.includes(type)
                  ? 'bg-primary-600 text-white'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              )}
            >
              {mediaTypeLabels[type] || type}
            </button>
          ))}
          {selectedTypes.length > 0 && (
            <button
              onClick={() => setSelectedTypes([])}
              className="px-3 py-1 text-sm text-gray-500 hover:text-gray-700"
            >
              Clear
            </button>
          )}
        </div>
      )}

      {isLoading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="card animate-pulse">
              <div className="h-6 bg-gray-200 rounded w-1/3 mb-2" />
              <div className="h-4 bg-gray-200 rounded w-2/3 mb-4" />
              <div className="h-20 bg-gray-200 rounded" />
            </div>
          ))}
        </div>
      ) : activeRecommendations.length > 0 ? (
        <div className="space-y-4">
          {activeRecommendations.map((rec) => (
            <div key={rec.id} className="card">
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="font-semibold text-gray-900">
                      {rec.media_item.title}
                    </h3>
                    {rec.saved && (
                      <Bookmark className="w-4 h-4 text-primary-600 fill-current" />
                    )}
                  </div>
                  <p className="text-sm text-gray-500 mt-1">
                    {rec.media_item.metadata.artist && (
                      <span>{rec.media_item.metadata.artist} • </span>
                    )}
                    {rec.media_item.metadata.director && (
                      <span>Dir. {rec.media_item.metadata.director} • </span>
                    )}
                    {rec.media_item.metadata.year && (
                      <span>{rec.media_item.metadata.year} • </span>
                    )}
                    <span className="capitalize">
                      {rec.media_item.media_type.replace('_', ' ')}
                    </span>
                  </p>
                  {rec.media_item.metadata.genre && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {(rec.media_item.metadata.genre as string[]).map((genre) => (
                        <span
                          key={genre}
                          className="px-2 py-0.5 text-xs bg-gray-100 text-gray-600 rounded"
                        >
                          {genre}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  {rec.score && (
                    <span className="px-2 py-1 text-sm font-medium bg-primary-50 text-primary-700 rounded">
                      {rec.score.toFixed(1)}
                    </span>
                  )}
                  <button
                    onClick={() => saveMutation.mutate(rec.id)}
                    disabled={rec.saved}
                    className={clsx(
                      'p-2 rounded-lg transition-colors',
                      rec.saved
                        ? 'text-primary-600 bg-primary-50'
                        : 'text-gray-400 hover:text-primary-600 hover:bg-primary-50'
                    )}
                    title="Save for later"
                  >
                    <Bookmark className={clsx('w-5 h-5', rec.saved && 'fill-current')} />
                  </button>
                  <button
                    onClick={() => dismissMutation.mutate(rec.id)}
                    className="p-2 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                    title="Not interested"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </div>
              </div>

              {/* Expandable reasoning */}
              {rec.reasoning && (
                <div className="mt-4">
                  <button
                    onClick={() =>
                      setExpandedId(expandedId === rec.id ? null : rec.id)
                    }
                    className="flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700"
                  >
                    {expandedId === rec.id ? (
                      <ChevronUp className="w-4 h-4" />
                    ) : (
                      <ChevronDown className="w-4 h-4" />
                    )}
                    Why we recommend this
                  </button>
                  {expandedId === rec.id && (
                    <p className="mt-2 text-sm text-gray-600 bg-gray-50 p-3 rounded-lg">
                      {rec.reasoning}
                    </p>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      ) : (
        <div className="card text-center py-12">
          <Sparkles className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            No recommendations yet
          </h3>
          <p className="text-gray-500 mb-4">
            {stats?.total
              ? 'Click "Generate New" to get personalized recommendations based on your likes'
              : 'Import some likes first, then generate recommendations'}
          </p>
          {stats?.total ? (
            <button
              onClick={() => generateMutation.mutate()}
              disabled={generateMutation.isPending}
              className="btn-primary"
            >
              {generateMutation.isPending ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : (
                <Sparkles className="w-4 h-4 mr-2" />
              )}
              Generate Recommendations
            </button>
          ) : null}
        </div>
      )}

      {/* Saved section */}
      {savedRecommendations.length > 0 && (
        <div className="mt-8">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">
            Saved ({savedRecommendations.length})
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {savedRecommendations.map((rec) => (
              <div key={rec.id} className="card">
                <h4 className="font-medium text-gray-900 truncate">
                  {rec.media_item.title}
                </h4>
                <p className="text-sm text-gray-500 capitalize">
                  {rec.media_item.media_type.replace('_', ' ')}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
