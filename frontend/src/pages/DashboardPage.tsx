import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Link2, Heart, Sparkles, ArrowRight, RefreshCw } from 'lucide-react'
import { likesApi, platformsApi, recommendationsApi } from '../services/api'
import clsx from 'clsx'

export default function DashboardPage() {
  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ['likes-stats'],
    queryFn: () => likesApi.stats().then((r) => r.data),
  })

  const { data: platforms, isLoading: platformsLoading } = useQuery({
    queryKey: ['platforms-connected'],
    queryFn: () => platformsApi.listConnected().then((r) => r.data),
  })

  const { data: recommendations, isLoading: recsLoading } = useQuery({
    queryKey: ['recommendations'],
    queryFn: () => recommendationsApi.list().then((r) => r.data),
  })

  const statCards = [
    {
      name: 'Connected Platforms',
      value: platforms?.length || 0,
      icon: Link2,
      href: '/platforms',
      color: 'bg-blue-500',
    },
    {
      name: 'Total Likes',
      value: stats?.total || 0,
      icon: Heart,
      href: '/likes',
      color: 'bg-pink-500',
    },
    {
      name: 'Recommendations',
      value: recommendations?.filter((r) => !r.dismissed).length || 0,
      icon: Sparkles,
      href: '/recommendations',
      color: 'bg-purple-500',
    },
  ]

  const isLoading = statsLoading || platformsLoading || recsLoading

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="mt-1 text-gray-600">
          Overview of your media collection and recommendations
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {statCards.map((stat) => (
          <Link key={stat.name} to={stat.href} className="card hover:shadow-md transition-shadow">
            <div className="flex items-center gap-4">
              <div className={clsx('p-3 rounded-lg text-white', stat.color)}>
                <stat.icon className="w-6 h-6" />
              </div>
              <div>
                <p className="text-sm text-gray-600">{stat.name}</p>
                <p className="text-2xl font-bold text-gray-900">
                  {isLoading ? '...' : stat.value}
                </p>
              </div>
            </div>
          </Link>
        ))}
      </div>

      {/* Quick actions */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Likes by type */}
        <div className="card">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Likes by Type</h2>
          {statsLoading ? (
            <div className="animate-pulse space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-8 bg-gray-200 rounded" />
              ))}
            </div>
          ) : stats?.by_type && Object.keys(stats.by_type).length > 0 ? (
            <div className="space-y-3">
              {Object.entries(stats.by_type).map(([type, count]) => (
                <div key={type} className="flex items-center justify-between">
                  <span className="text-gray-700 capitalize">
                    {type.replace('_', ' ')}
                  </span>
                  <span className="font-medium text-gray-900">{count}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-gray-500 text-sm">
              No likes yet. Connect a platform to import your media.
            </p>
          )}
        </div>

        {/* Recent recommendations */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">
              Recent Recommendations
            </h2>
            <Link
              to="/recommendations"
              className="text-sm text-primary-600 hover:text-primary-700 flex items-center gap-1"
            >
              View all
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
          {recsLoading ? (
            <div className="animate-pulse space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-12 bg-gray-200 rounded" />
              ))}
            </div>
          ) : recommendations && recommendations.length > 0 ? (
            <div className="space-y-3">
              {recommendations.slice(0, 5).map((rec) => (
                <div
                  key={rec.id}
                  className="flex items-center gap-3 p-2 rounded-lg hover:bg-gray-50"
                >
                  <div className="flex-1 min-w-0">
                    <p className="font-medium text-gray-900 truncate">
                      {rec.media_item.title}
                    </p>
                    <p className="text-xs text-gray-500 capitalize">
                      {rec.media_item.media_type.replace('_', ' ')}
                    </p>
                  </div>
                  {rec.score && (
                    <span className="text-sm font-medium text-primary-600">
                      {rec.score.toFixed(1)}
                    </span>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-4">
              <p className="text-gray-500 text-sm mb-3">
                No recommendations yet. Import some likes first!
              </p>
              <Link to="/recommendations" className="btn-primary text-sm">
                <RefreshCw className="w-4 h-4 mr-2" />
                Generate Recommendations
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Getting started */}
      {platforms?.length === 0 && (
        <div className="card bg-gradient-to-r from-primary-50 to-primary-100 border-primary-200">
          <h2 className="text-lg font-semibold text-gray-900 mb-2">
            Get Started
          </h2>
          <p className="text-gray-600 mb-4">
            Connect your first platform to start importing your liked media and
            get personalized recommendations.
          </p>
          <Link to="/platforms" className="btn-primary">
            <Link2 className="w-4 h-4 mr-2" />
            Connect a Platform
          </Link>
        </div>
      )}
    </div>
  )
}
