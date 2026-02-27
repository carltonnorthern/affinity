import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { Save, Download, Trash2, Loader2, AlertTriangle } from 'lucide-react'
import { userApi, authApi } from '../services/api'
import { useAuthStore } from '../stores/auth'
import type { User } from '../types'

export default function SettingsPage() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const { logout } = useAuthStore()

  const [displayName, setDisplayName] = useState('')
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false)

  const { data: user, isLoading } = useQuery<User>({
    queryKey: ['user'],
    queryFn: () => userApi.getMe().then((r) => r.data),
  })

  useEffect(() => {
    if (user) {
      setDisplayName(user.display_name || '')
    }
  }, [user])

  const updateMutation = useMutation({
    mutationFn: (data: { display_name?: string }) => userApi.updateMe(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['user'] })
    },
  })

  const exportMutation = useMutation({
    mutationFn: () => userApi.exportData(),
    onSuccess: (response) => {
      // Download the file
      const blob = new Blob([response.data], { type: 'application/json' })
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `media-recommender-export-${new Date().toISOString().split('T')[0]}.json`
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      document.body.removeChild(a)
    },
  })

  const deleteMutation = useMutation({
    mutationFn: () => userApi.deleteMe(),
    onSuccess: async () => {
      try {
        await authApi.logout()
      } catch {
        // Ignore
      }
      logout()
      navigate('/login')
    },
  })

  const handleSave = () => {
    updateMutation.mutate({ display_name: displayName || undefined })
  }

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="w-8 h-8 animate-spin text-primary-600" />
      </div>
    )
  }

  return (
    <div className="max-w-2xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
        <p className="mt-1 text-gray-600">Manage your account and preferences</p>
      </div>

      {/* Profile settings */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Profile</h2>

        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Email
            </label>
            <input
              type="email"
              value={user?.email || ''}
              disabled
              className="input bg-gray-50"
            />
            <p className="mt-1 text-xs text-gray-500">
              Email cannot be changed
            </p>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Display Name
            </label>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Enter your display name"
              className="input"
            />
          </div>

          <button
            onClick={handleSave}
            disabled={updateMutation.isPending}
            className="btn-primary"
          >
            {updateMutation.isPending ? (
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
            ) : (
              <Save className="w-4 h-4 mr-2" />
            )}
            Save Changes
          </button>
        </div>
      </div>

      {/* Data export */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Export Your Data
        </h2>
        <p className="text-gray-600 mb-4">
          Download a copy of all your data including your profile, connected
          platforms, likes, and recommendations.
        </p>
        <button
          onClick={() => exportMutation.mutate()}
          disabled={exportMutation.isPending}
          className="btn-secondary"
        >
          {exportMutation.isPending ? (
            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
          ) : (
            <Download className="w-4 h-4 mr-2" />
          )}
          Export Data
        </button>
      </div>

      {/* Delete account */}
      <div className="card border-red-200">
        <h2 className="text-lg font-semibold text-red-600 mb-4">Danger Zone</h2>
        <p className="text-gray-600 mb-4">
          Once you delete your account, there is no going back. All your data
          will be permanently removed.
        </p>

        {showDeleteConfirm ? (
          <div className="p-4 bg-red-50 rounded-lg">
            <div className="flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 text-red-600 mt-0.5" />
              <div>
                <p className="font-medium text-red-800">
                  Are you absolutely sure?
                </p>
                <p className="text-sm text-red-600 mt-1">
                  This action cannot be undone. This will permanently delete
                  your account and remove all associated data.
                </p>
                <div className="mt-4 flex gap-2">
                  <button
                    onClick={() => deleteMutation.mutate()}
                    disabled={deleteMutation.isPending}
                    className="btn-danger"
                  >
                    {deleteMutation.isPending ? (
                      <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    ) : (
                      <Trash2 className="w-4 h-4 mr-2" />
                    )}
                    Yes, delete my account
                  </button>
                  <button
                    onClick={() => setShowDeleteConfirm(false)}
                    className="btn-secondary"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <button
            onClick={() => setShowDeleteConfirm(true)}
            className="btn-danger"
          >
            <Trash2 className="w-4 h-4 mr-2" />
            Delete Account
          </button>
        )}
      </div>
    </div>
  )
}
