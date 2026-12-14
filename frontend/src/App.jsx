
import { useState, useEffect } from 'react'
import Login from './login.jsx'

function App() {
  const [darkMode, setDarkMode] = useState(true)
  const [activePage, setActivePage] = useState('Dashboard')
  const [token, setToken] = useState(null)

  const [documents, setDocuments] = useState([])
  const [selectedDocuments, setSelectedDocuments] = useState([])
  const [deletedDocuments, setDeletedDocuments] = useState([])
  const [loadingTrash, setLoadingTrash] = useState(false)
  const [loadingDocuments, setLoadingDocuments] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [selectedFile, setSelectedFile] = useState(null)
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedType, setSelectedType] = useState('All')
  const [documentError, setDocumentError] = useState('')
  const [documentMessage, setDocumentMessage] = useState('')

  const API_URL = 'http://127.0.0.1:8000'

  // Load documents from backend
  const loadDocuments = async () => {
    if (!token) return

    setLoadingDocuments(true)
    setDocumentError('')

    try {
      const response = await fetch(`${API_URL}/api/documents/`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      })

      if (!response.ok) {
        throw new Error('Could not load documents')
      }

      const data = await response.json()
      setDocuments(data)
    } catch (error) {
      setDocumentError(error.message)
    } finally {
      setLoadingDocuments(false)
    }
  }
  // Load deleted documents from Recycle Bin
const loadTrash = async () => {
  if (!token) return

  setLoadingTrash(true)

  try {
    const response = await fetch(
      `${API_URL}/api/documents/trash`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    )

    if (!response.ok) {
      throw new Error('Could not load Recycle Bin')
    }

    const data = await response.json()
    setDeletedDocuments(data)
  } catch (error) {
    setDocumentError(error.message)
  } finally {
    setLoadingTrash(false)
  }
}

  // Load documents after login
useEffect(() => {
  if (token) {
    loadDocuments()
    loadTrash()
  }
}, [token])
  // Upload and encrypt document
  const handleUpload = async () => {
    if (!selectedFile) {
      setDocumentError('Please select a document first.')
      return
    }

    setUploading(true)
    setDocumentError('')
    setDocumentMessage('')

    try {
      const formData = new FormData()
      formData.append('file', selectedFile)

      const response = await fetch(`${API_URL}/api/documents/upload`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: formData,
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Document upload failed')
      }

      setDocumentMessage(
        'Document uploaded and encrypted successfully!'
      )
      setSelectedFile(null)
      // Select or deselect an individual document
      const handleSelectDocument = (documentId) => {
        setSelectedDocuments((previous) =>
          previous.includes(documentId)
          ? previous.filter((id) => id !== documentId)
          : [...previous, documentId]
        )
      }
      // Select or deselect all filtered documents
    const handleSelectAll = () => {
      const filteredIds = filteredDocuments.map((doc) => doc._id)
      const allSelected = filteredIds.every((id) =>
        selectedDocuments.includes(id)
    )
    if (allSelected) {
      setSelectedDocuments((previous) =>
        previous.filter((id) => !filteredIds.includes(id))
    )
  } else {
    setSelectedDocuments((previous) => [
      ...new Set([...previous, ...filteredIds]),
    ])
  }
}

      // Clear the file input
      const fileInput = document.getElementById('document-upload')
      if (fileInput) {
        fileInput.value = ''
      }

      await loadDocuments()
    } catch (error) {
      setDocumentError(error.message)
    } finally {
      setUploading(false)
    }
  }

  // Download and decrypt document
  const handleDownload = async (doc) => {
    try {
      setDocumentError('')
      setDocumentMessage('')

      const response = await fetch(
        `${API_URL}/api/documents/${doc._id}/download`,
        {
          method: 'GET',
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      )

      if (!response.ok) {
        let errorMessage = 'Download failed'

        try {
          const errorData = await response.json()
          errorMessage = errorData.detail || errorMessage
        } catch {
          // Keep default error message
        }

        throw new Error(errorMessage)
      }

      const blob = await response.blob()
      const downloadUrl = window.URL.createObjectURL(blob)

      const link = document.createElement('a')
      link.href = downloadUrl
      link.download = doc.original_filename || doc.title

      document.body.appendChild(link)
      link.click()
      link.remove()

      // Revoke URL after the browser has started downloading
      setTimeout(() => {
        window.URL.revokeObjectURL(downloadUrl)
      }, 1000)

      setDocumentMessage(
        'Document decrypted and downloaded successfully!'
      )
    } catch (error) {
      setDocumentError(error.message)
    }
  }
  // Restore document from Recycle Bin
  const handleRestore = async (documentId) => {
    try {
      setDocumentError('')
      setDocumentMessage('')
      const response = await fetch(
        `${API_URL}/api/documents/${documentId}/restore`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      )
      const data = await response.json()

      if (!response.ok) { 

      }

      setDocumentMessage('Document restored successfully!')

      await loadDocuments()
      await loadTrash()
    } catch (error) {
      setDocumentError(error.message)
    }
  }
  // Permanently delete document from Recycle Bin
  const handlePermanentDelete = async (documentId) => {
    const confirmed = window.confirm(
      'Are you sure you want to permanently delete this document? This action cannot be undone.'
    )
    if (!confirmed) return
    try {
      setDocumentError('')
      setDocumentMessage('')

      const response = await fetch(
        `${API_URL}/api/documents/trash/${documentId}`,
        {
          method: 'DELETE',
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      )
    

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'Permanent deletion failed')
    }

    setDocumentMessage('Document permanently deleted.')

    await loadTrash()
  } catch (error) {
    setDocumentError(error.message)
  }
}


  // Search documents by filename or title
  const filteredDocuments = documents.filter((doc) => {
  const search = searchTerm.toLowerCase().trim()

  const matchesSearch =
    (doc.title || '').toLowerCase().includes(search) ||
    (doc.original_filename || '').toLowerCase().includes(search)

  const matchesType =
    selectedType === 'All' ||
    (doc.file_type || '').toLowerCase() ===
      `.${selectedType.toLowerCase()}`

  return matchesSearch && matchesType
})

  // Sidebar navigation
  const navigation = [
  { name: 'Dashboard', icon: '▦' },
  { name: 'My Documents', icon: '▤' },
  { name: 'Recycle Bin', icon: '🗑' },
  { name: 'Security Center', icon: '⬡' },
  { name: 'Key Management', icon: '⚿' },
  { name: 'Activity Logs', icon: '◷' },
  { name: 'Settings', icon: '⚙' },
]

  // Theme styles
  const bg = darkMode
    ? 'bg-[#0b1120] text-white'
    : 'bg-slate-100 text-slate-900'

  const panel = darkMode
    ? 'bg-[#151f32] border-slate-700'
    : 'bg-white border-slate-200'

  const muted = darkMode
    ? 'text-slate-400'
    : 'text-slate-500'

  const hover = darkMode
    ? 'hover:bg-slate-800'
    : 'hover:bg-slate-100'

  // Login screen
  if (!token) {
    return (
      <Login
        onLogin={(accessToken) => setToken(accessToken)}
        onShowRegister={() =>
          alert('Registration page will be added next.')
        }
      />
    )
  }

  return (
    <div className={`min-h-screen ${bg} transition-colors duration-300`}>
      <div className="flex min-h-screen">

        {/* Sidebar */}
        <aside
          className={`hidden md:flex w-64 min-w-64 h-screen sticky top-0 flex-col border-r ${panel} p-5`}
        >
          {/* Logo */}
          <div className="flex items-center gap-3 mb-10">
            <div className="w-11 h-11 shrink-0 rounded-xl bg-cyan-500 flex items-center justify-center text-2xl text-white">
              ◈
            </div>

            <div>
              <h1 className="font-bold text-lg">
                Quantum Vault
              </h1>
              <p className={`text-xs ${muted}`}>
                Secure Digital Storage
              </p>
            </div>
          </div>

          {/* Navigation heading */}
          <p className={`text-xs uppercase tracking-widest mb-4 ${muted}`}>
            Workspace
          </p>

          {/* Navigation links */}
          <nav className="flex flex-col gap-2">
            {navigation.map((item) => (
              <button
                key={item.name}
                onClick={() => setActivePage(item.name)}
                className={`w-full min-h-11 flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium text-left transition-colors duration-200 ${
                  activePage === item.name
                    ? 'bg-cyan-500 text-white shadow-md shadow-cyan-500/20'
                    : `${muted} ${hover}`
                }`}
              >
                <span className="w-6 text-center text-lg">
                  {item.icon}
                </span>
                <span>{item.name}</span>
              </button>
            ))}
          </nav>

          {/* Bottom information */}
          <div className={`mt-auto rounded-xl p-4 border ${panel}`}>
            <div className="text-cyan-400 text-2xl mb-2">
              ⬡
            </div>
            <p className="font-semibold text-sm">
              Quantum-ready vision
            </p>
            <p className={`text-xs mt-2 leading-5 ${muted}`}>
              Building a safer future for your digital documents.
            </p>
          </div>
        </aside>

        {/* Main Content */}
        <main className="flex-1 min-w-0 p-5 md:p-8">

          {/* Top Bar */}
          <header className="flex flex-wrap items-center justify-between gap-4 mb-8">
            <div>
              <p className={`text-sm ${muted}`}>
                Workspace / {activePage}
              </p>
              <h2 className="text-2xl md:text-3xl font-bold mt-1">
                {activePage}
              </h2>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => setDarkMode(!darkMode)}
                className={`rounded-xl border px-4 py-2 text-sm ${panel} ${hover}`}
              >
                {darkMode ? '☀ Light Mode' : '☾ Dark Mode'}
              </button>

              <div className="w-10 h-10 rounded-full bg-cyan-600 flex items-center justify-center font-bold text-white">
                V
              </div>
            </div>
          </header>

          {/* Dashboard */}
          {activePage === 'Dashboard' ? (
            <>
              {/* Welcome */}
              <section className={`rounded-2xl p-6 md:p-8 mb-7 border ${panel}`}>
                <div className="flex flex-col md:flex-row justify-between gap-6 items-start">
                  <div>
                    <p className="text-cyan-400 font-medium text-sm mb-3">
                      YOUR SECURE DIGITAL SPACE
                    </p>

                    <h3 className="text-2xl md:text-3xl font-bold">
                      Welcome to your Digital Vault
                    </h3>

                    <p className={`mt-3 max-w-xl text-sm leading-6 ${muted}`}>
                      Store, organize and protect your important documents
                      with a future-focused quantum-safe security architecture.
                    </p>

                    <button
                      onClick={() => setActivePage('My Documents')}
                      className="mt-5 rounded-xl bg-cyan-500 hover:bg-cyan-600 px-5 py-3 text-white font-semibold text-sm"
                    >
                      Explore Documents →
                    </button>
                  </div>

                  <div className="text-7xl text-cyan-400 self-center md:mr-8">
                    ◈
                  </div>
                </div>
              </section>

              {/* Statistics */}
              <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-7">
                {[
                  {
                    label: 'Total Documents',
                    value: documents.length.toString().padStart(2, '0'),
                    icon: '▤',
                    color: 'text-cyan-400',
                  },
                  {
                    label: 'Storage Used',
                    value: `${(
                      documents.reduce(
                        (total, doc) => total + (doc.file_size || 0),
                        0
                      ) / (1024 * 1024)
                    ).toFixed(2)} MB`,
                    icon: '▥',
                    color: 'text-violet-400',
                  },
                  {
                    label: 'Security Status',
                    value: 'Setup Pending',
                    icon: '⬡',
                    color: 'text-amber-400',
                  },
                  {
                    label: 'Recent Activities',
                    value: '—',
                    icon: '◷',
                    color: 'text-emerald-400',
                  },
                ].map((stat) => (
                  <div
                    key={stat.label}
                    className={`rounded-2xl border p-5 ${panel}`}
                  >
                    <div className="flex justify-between items-center">
                      <p className={`text-sm ${muted}`}>
                        {stat.label}
                      </p>
                      <span className={`text-2xl ${stat.color}`}>
                        {stat.icon}
                      </span>
                    </div>

                    <h3 className="text-2xl font-bold mt-4">
                      {stat.value}
                    </h3>
                  </div>
                ))}
              </section>

              {/* Security Architecture */}
              <section className={`rounded-2xl border p-6 mb-7 ${panel}`}>
                <div className="flex justify-between items-center mb-5">
                  <div>
                    <h3 className="font-bold text-lg">
                      Security Architecture
                    </h3>
                    <p className={`text-sm mt-1 ${muted}`}>
                      Cryptographic technologies planned for the vault
                    </p>
                  </div>

                  <span className="text-cyan-400 text-2xl">
                    ⬡
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  {[
                    ['AES-256-GCM', 'Symmetric encryption'],
                    ['ML-KEM', 'Post-quantum key encapsulation'],
                    ['ML-DSA', 'Post-quantum digital signatures'],
                    ['HKDF', 'Key derivation'],
                  ].map(([name, description]) => (
                    <div
                      key={name}
                      className={`rounded-xl p-4 ${
                        darkMode ? 'bg-slate-800' : 'bg-slate-50'
                      }`}
                    >
                      <p className="font-bold text-cyan-400">
                        {name}
                      </p>
                      <p className={`text-xs mt-2 leading-5 ${muted}`}>
                        {description}
                      </p>
                      <p className="text-xs text-amber-500 mt-3">
                        Configuration pending
                      </p>
                    </div>
                  ))}
                </div>
              </section>

              {/* Recent Documents */}
              <section className={`rounded-2xl border p-6 ${panel}`}>
                <div className="flex justify-between items-center mb-5">
                  <div>
                    <h3 className="font-bold text-lg">
                      Recent Documents
                    </h3>
                    <p className={`text-sm mt-1 ${muted}`}>
                      Your document overview
                    </p>
                  </div>

                  <button
                    onClick={() => setActivePage('My Documents')}
                    className="text-cyan-400 text-sm font-semibold"
                  >
                    View All →
                  </button>
                </div>

                {loadingDocuments ? (
                  <p className={muted}>
                    Loading documents...
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm text-left">
                      <thead className={muted}>
                        <tr className="border-b border-slate-500/20">
                          <th className="py-3">Document</th>
                          <th className="py-3">Type</th>
                          <th className="py-3">Size</th>
                          <th className="py-3">Date Added</th>
                        </tr>
                      </thead>

                      <tbody>
                        {documents.length === 0 ? (
                          <tr>
                            <td
                              colSpan="4"
                              className={`py-5 text-center ${muted}`}
                            >
                              No documents uploaded yet.
                            </td>
                          </tr>
                        ) : (
                          documents.slice(0, 5).map((doc) => (
                            <tr
                              key={doc._id}
                              className="border-b border-slate-500/10"
                            >
                              <td className="py-4 font-medium">
                                {doc.title}
                              </td>

                              <td className="py-4 uppercase">
                                {doc.file_type?.replace('.', '')}
                              </td>

                              <td className={`py-4 ${muted}`}>
                                {(
                                  (doc.file_size || 0) /
                                  (1024 * 1024)
                                ).toFixed(2)} MB
                              </td>

                              <td className={`py-4 ${muted}`}>
                                {new Date(
                                  doc.created_at
                                ).toLocaleDateString()}
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            </>
          ) : activePage === 'My Documents' ? (

            /* My Documents */
            <section className={`rounded-2xl border p-6 ${panel}`}>
              <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
                <div>
                  <h3 className="text-xl font-bold">
                    My Documents
                  </h3>
                  <p className={`text-sm mt-1 ${muted}`}>
                    Upload and manage your encrypted documents.
                  </p>
                </div>

                <span className="text-cyan-400 text-sm font-semibold">
                  AES-256-GCM Protected
                </span>
              </div>

              {/* Upload Area */}
              <div
                className={`rounded-xl border border-dashed p-6 mb-6 ${
                  darkMode
                    ? 'border-slate-600'
                    : 'border-slate-300'
                }`}
              >
                <label className="block font-medium mb-3">
                  Select a document
                </label>

                {/* Choose File Button */}
                <label
                  htmlFor="document-upload"
                  className="inline-flex items-center gap-2 cursor-pointer rounded-xl bg-cyan-500 hover:bg-cyan-600 px-5 py-3 text-white text-sm font-semibold transition duration-200 shadow-md"
                >
                  <span>📁</span>
                  Choose File
                </label>

                <input
                  id="document-upload"
                  type="file"
                  accept=".pdf,.docx,.png,.jpg,.jpeg"
                  onChange={(event) => {
                    setSelectedFile(
                      event.target.files?.[0] || null
                    )
                    setDocumentError('')
                    setDocumentMessage('')
                  }}
                  className="hidden"
                />

                {selectedFile && (
                  <p className={`text-sm mt-3 ${muted}`}>
                    Selected: {selectedFile.name}
                  </p>
                )}

                {/* Upload Button */}
                <button
                  onClick={handleUpload}
                  disabled={!selectedFile || uploading}
                  className="mt-4 rounded-xl bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 px-5 py-3 text-white text-sm font-semibold"
                >
                  {uploading
                    ? 'Uploading...'
                    : 'Upload & Encrypt'}
                </button>
              </div>

              {/* Messages */}
              {documentError && (
                <p className="text-red-400 text-sm mb-4">
                  {documentError}
                </p>
              )}

              {documentMessage && (
                <p className="text-emerald-400 text-sm mb-4">
                  {documentMessage}
                </p>
              )}

              {/* Document List Header */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
                <h4 className="font-bold">
                  Uploaded Documents
                </h4>

                <div className="flex flex-col sm:flex-row gap-3">
                  {/* Search Documents */}
                  <input
                    type="text"
                    placeholder="Search documents..."
                    value={searchTerm}
                    onChange={(event) =>
                      setSearchTerm(event.target.value)
                    }
                    className={`w-full sm:w-72 rounded-xl border px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-cyan-500 ${
                      darkMode
                        ? 'bg-slate-800 border-slate-700 text-white'
                        : 'bg-white border-slate-300 text-slate-900'
                    }`}
                  />
                  {/* File Type Filter */}
                  <select
                   value={selectedType}
                   onChange={(event) => setSelectedType(event.target.value)}
                   className={`w-full sm:w-40 rounded-xl border px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-cyan-500 ${
                    darkMode
                    ? 'bg-slate-800 border-slate-700 text-white'
                    : 'bg-white border-slate-300 text-slate-900'
                    }`}
                  >
                    <option value="All">All Types</option>
                    <option value="pdf">PDF</option>
                    <option value="docx">DOCX</option>
                    <option value="png">PNG</option>
                    <option value="jpg">JPG</option>
                    <option value="jpeg">JPEG</option>
                  </select>
 
 

                  {/* Refresh Documents */}
                  <button
                    onClick={loadDocuments}
                    disabled={loadingDocuments}
                    className="text-cyan-400 text-sm px-3 py-2 rounded-xl hover:bg-slate-800 transition"
                  >
                    {loadingDocuments
                      ? 'Refreshing...'
                      : '↻ Refresh'}
                  </button>
                </div>
              </div>

              {/* Document Table */}
              {loadingDocuments ? (
                <p className={muted}>
                  Loading documents...
                </p>
              ) : filteredDocuments.length === 0 ? (
                <p className={muted}>
                  {searchTerm
                    ? 'No matching documents found.'
                    : 'No documents uploaded yet.'}
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className={muted}>
                      <tr className="border-b border-slate-500/20">
                        <th className="py-3">
                            <input
                            type="checkbox"
                            checked={
                              filteredDocuments.length > 0 &&
                              filteredDocuments.every((doc) =>
                                selectedDocuments.includes(doc._id)
                            )
                          }
                          onChange={handleSelectAll}
                          aria-label="Select all documents"
                          />
                        </th>
                        <th className="py-3">Document</th>
                        <th className="py-3">Type</th>
                        <th className="py-3">Size</th>
                        <th className="py-3">Date Added</th>
                        <th className="py-3">Action</th>
                      </tr>
                    </thead>

                    <tbody>
                      {filteredDocuments.map((doc) => (
                        <tr
                          key={doc._id}
                          className="border-b border-slate-500/10"
                        >
                          <td className="py-4 font-medium">
                            {doc.title}
                          </td>

                          <td className="py-4 uppercase">
                            {doc.file_type?.replace('.', '')}
                          </td>

                          <td className={`py-4 ${muted}`}>
                            {(
                              (doc.file_size || 0) /
                              (1024 * 1024)
                            ).toFixed(2)} MB
                          </td>

                          <td className={`py-4 ${muted}`}>
                            {new Date(
                              doc.created_at
                            ).toLocaleDateString()}
                          </td>

                          <td className="py-4">
                            <button
                              onClick={() => handleDownload(doc)}
                              className="rounded-lg bg-cyan-500 hover:bg-cyan-600 px-3 py-2 text-white text-xs font-semibold"
                            >
                              ↓ Download
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          
          ) : activePage === 'Recycle Bin' ? (

            /* Recycle Bin */
            <section className={`rounded-2xl border p-6 ${panel}`}>

              {/* Recycle Bin Header */}
              <div className="mb-6">
                <h3 className="text-xl font-bold">
                  Recycle Bin
                </h3>

                <p className={`text-sm mt-1 ${muted}`}>
                  Restore or permanently delete your removed documents.
                </p>
              </div>

              {/* Success and Error Messages */}
              {documentError && (
                <p className="text-red-400 text-sm mb-4">
                  {documentError}
                </p>
              )}

              {documentMessage && (
                <p className="text-emerald-400 text-sm mb-4">
                  {documentMessage}
                </p>
              )}

              {/* Loading State */}
              {loadingTrash ? (
                <p className={muted}>
                  Loading deleted documents...
                </p>

              ) : deletedDocuments.length === 0 ? (

                /* Empty Recycle Bin */
                <div className="text-center py-12">
                  <div className="text-5xl mb-4">
                    🗑️
                  </div>

                  <h4 className="font-semibold text-lg">
                    Your Recycle Bin is empty
                  </h4>

                  <p className={`text-sm mt-2 ${muted}`}>
                    Deleted documents will appear here.
                  </p>
                </div>

              ) : (

                /* Deleted Documents Table */
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">

                    <thead className={muted}>
                      <tr className="border-b border-slate-500/20">
                        <th className="py-3">Document</th>
                        <th className="py-3">Type</th>
                        <th className="py-3">Size</th>
                        <th className="py-3">Actions</th>
                      </tr>
                    </thead>

                    <tbody>
                      {deletedDocuments.map((doc) => (
                        <tr
                          key={doc._id}
                          className="border-b border-slate-500/10"
                        >

                          <td className="py-4 font-medium">
                            {doc.title}
                          </td>

                          <td className="py-4 uppercase">
                            {doc.file_type?.replace('.', '')}
                          </td>

                          <td className={`py-4 ${muted}`}>
                            {(
                              (doc.file_size || 0) /
                              (1024 * 1024)
                            ).toFixed(2)} MB
                          </td>

                          <td className="py-4">
                            <div className="flex flex-wrap gap-2">

                              {/* Restore Button */}
                              <button
                                onClick={() => handleRestore(doc._id)}
                                className="rounded-lg bg-emerald-600 hover:bg-emerald-700 px-3 py-2 text-white text-xs font-semibold transition"
                              >
                                ↶ Restore
                              </button>

                              {/* Permanent Delete Button */}
                              <button
                                onClick={() =>
                                  handlePermanentDelete(doc._id)
                                }
                                className="rounded-lg bg-red-600 hover:bg-red-700 px-3 py-2 text-white text-xs font-semibold transition"
                              >
                                Delete Forever
                              </button>

                            </div>
                          </td>

                        </tr>
                      ))}
                    </tbody>

                  </table>
                </div>
              )}

            </section>

         
          ) : activePage === 'Recycle Bin' ? (

            /* Recycle Bin */
            <section className={`rounded-2xl border p-6 ${panel}`}>

              {/* Recycle Bin Header */}
              <div className="mb-6">
                <h3 className="text-xl font-bold">
                  Recycle Bin
                </h3>

                <p className={`text-sm mt-1 ${muted}`}>
                  Restore or permanently delete your removed documents.
                </p>
              </div>

              {/* Success and Error Messages */}
              {documentError && (
                <p className="text-red-400 text-sm mb-4">
                  {documentError}
                </p>
              )}

              {documentMessage && (
                <p className="text-emerald-400 text-sm mb-4">
                  {documentMessage}
                </p>
              )}

              {/* Loading State */}
              {loadingTrash ? (
                <p className={muted}>
                  Loading deleted documents...
                </p>

              ) : deletedDocuments.length === 0 ? (

                /* Empty Recycle Bin */
                <div className="text-center py-12">
                  <div className="text-5xl mb-4">
                    🗑️
                  </div>

                  <h4 className="font-semibold text-lg">
                    Your Recycle Bin is empty
                  </h4>

                  <p className={`text-sm mt-2 ${muted}`}>
                    Deleted documents will appear here.
                  </p>
                </div>

              ) : (

                /* Deleted Documents Table */
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">

                    <thead className={muted}>
                      <tr className="border-b border-slate-500/20">
                        <th className="py-3">Document</th>
                        <th className="py-3">Type</th>
                        <th className="py-3">Size</th>
                        <th className="py-3">Actions</th>
                      </tr>
                    </thead>

                    <tbody>
                      {deletedDocuments.map((doc) => (
                        <tr
                          key={doc._id}
                          className="border-b border-slate-500/10"
                        >

                          <td className="py-4 font-medium">
                            {doc.title}
                          </td>

                          <td className="py-4 uppercase">
                            {doc.file_type?.replace('.', '')}
                          </td>

                          <td className={`py-4 ${muted}`}>
                            {(
                              (doc.file_size || 0) /
                              (1024 * 1024)
                            ).toFixed(2)} MB
                          </td>

                          <td className="py-4">
                            <div className="flex flex-wrap gap-2">

                              {/* Restore Button */}
                              <button
                                onClick={() => handleRestore(doc._id)}
                                className="rounded-lg bg-emerald-600 hover:bg-emerald-700 px-3 py-2 text-white text-xs font-semibold transition"
                              >
                                ↶ Restore
                              </button>

                              {/* Permanent Delete Button */}
                              <button
                                onClick={() =>
                                  handlePermanentDelete(doc._id)
                                }
                                className="rounded-lg bg-red-600 hover:bg-red-700 px-3 py-2 text-white text-xs font-semibold transition"
                              >
                                Delete Forever
                              </button>

                            </div>
                          </td>

                        </tr>
                      ))}
                    </tbody>

                  </table>
                </div>
              )}

            </section>

          
          ) : activePage === 'Recycle Bin' ? (

            /* Recycle Bin */
            <section className={`rounded-2xl border p-6 ${panel}`}>

              {/* Recycle Bin Header */}
              <div className="mb-6">
                <h3 className="text-xl font-bold">
                  Recycle Bin
                </h3>

                <p className={`text-sm mt-1 ${muted}`}>
                  Restore or permanently delete your removed documents.
                </p>
              </div>

              {/* Success and Error Messages */}
              {documentError && (
                <p className="text-red-400 text-sm mb-4">
                  {documentError}
                </p>
              )}

              {documentMessage && (
                <p className="text-emerald-400 text-sm mb-4">
                  {documentMessage}
                </p>
              )}

              {/* Loading State */}
              {loadingTrash ? (
                <p className={muted}>
                  Loading deleted documents...
                </p>

              ) : deletedDocuments.length === 0 ? (

                /* Empty Recycle Bin */
                <div className="text-center py-12">
                  <div className="text-5xl mb-4">
                    🗑️
                  </div>

                  <h4 className="font-semibold text-lg">
                    Your Recycle Bin is empty
                  </h4>

                  <p className={`text-sm mt-2 ${muted}`}>
                    Deleted documents will appear here.
                  </p>
                </div>

              ) : (

                /* Deleted Documents Table */
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">

                    <thead className={muted}>
                      <tr className="border-b border-slate-500/20">
                        <th className="py-3">Document</th>
                        <th className="py-3">Type</th>
                        <th className="py-3">Size</th>
                        <th className="py-3">Actions</th>
                      </tr>
                    </thead>

                    <tbody>
                      {deletedDocuments.map((doc) => (
                        <tr
                          key={doc._id}
                          className="border-b border-slate-500/10"
                        >

                          <td className="py-4 font-medium">
                            {doc.title}
                          </td>

                          <td className="py-4 uppercase">
                            {doc.file_type?.replace('.', '')}
                          </td>

                          <td className={`py-4 ${muted}`}>
                            {(
                              (doc.file_size || 0) /
                              (1024 * 1024)
                            ).toFixed(2)} MB
                          </td>

                          <td className="py-4">
                            <div className="flex flex-wrap gap-2">

                              {/* Restore Button */}
                              <button
                                onClick={() => handleRestore(doc._id)}
                                className="rounded-lg bg-emerald-600 hover:bg-emerald-700 px-3 py-2 text-white text-xs font-semibold transition"
                              >
                                ↶ Restore
                              </button>

                              {/* Permanent Delete Button */}
                              <button
                                onClick={() =>
                                  handlePermanentDelete(doc._id)
                                }
                                className="rounded-lg bg-red-600 hover:bg-red-700 px-3 py-2 text-white text-xs font-semibold transition"
                              >
                                Delete Forever
                              </button>

                            </div>
                          </td>

                        </tr>
                      ))}
                    </tbody>

                  </table>
                </div>
              )}

            </section>
            ) : activePage === 'Recycle Bin' ? (
               /* Recycle Bin */
            <section className={`rounded-2xl border p-6 ${panel}`}>

              {/* Recycle Bin Header */}
              <div className="mb-6">
                <h3 className="text-xl font-bold">
                  Recycle Bin
                </h3>
                 <p className={`text-sm mt-1 ${muted}`}>
                  Restore or permanently delete your removed documents.
                </p>
              </div>
               {/* Success and Error Messages */}
              {documentError && (
                <p className="text-red-400 text-sm mb-4">
                  {documentError}
                </p>
              )}
               {documentMessage && (
                <p className="text-emerald-400 text-sm mb-4">
                  {documentMessage}
                </p>
              )}

              {/* Loading State */}
              {loadingTrash ? (
                <p className={muted}>
                  Loading deleted documents...
                </p>
                 ) : deletedDocuments.length === 0 ? (

                /* Empty Recycle Bin */
                <div className="text-center py-12">
                  <div className="text-5xl mb-4">
                    🗑️
                  </div>

                  <h4 className="font-semibold text-lg">
                    Your Recycle Bin is empty
                  </h4>

                  <p className={`text-sm mt-2 ${muted}`}>
                    Deleted documents will appear here.
                  </p>
                </div>
                ) : (

                /* Deleted Documents Table */
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">

                    <thead className={muted}>
                      <tr className="border-b border-slate-500/20">
                        <th className="py-3">Document</th>
                        <th className="py-3">Type</th>
                        <th className="py-3">Size</th>
                        <th className="py-3">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {deletedDocuments.map((doc) => (
                        <tr
                          key={doc._id}
                          className="border-b border-slate-500/10"
                        >

                          <td className="py-4 font-medium">
                            {doc.title}
                          </td>

                          <td className="py-4 uppercase">
                            {doc.file_type?.replace('.', '')}
                          </td>

                          <td className={`py-4 ${muted}`}>
                            {(
                              (doc.file_size || 0) /
                              (1024 * 1024)
                            ).toFixed(2)} MB
                          </td>

                          <td className="py-4">
                            <div className="flex flex-wrap gap-2">

                              {/* Restore Button */}
                              <button
                                onClick={() => handleRestore(doc._id)}
                                className="rounded-lg bg-emerald-600 hover:bg-emerald-700 px-3 py-2 text-white text-xs font-semibold transition"
                              >
                                ↶ Restore
                              </button>

                              {/* Permanent Delete Button */}
                              <button
                                onClick={() =>
                                  handlePermanentDelete(doc._id)
                                }
                                className="rounded-lg bg-red-600 hover:bg-red-700 px-3 py-2 text-white text-xs font-semibold transition"
                              >
                                Delete Forever
                              </button>

                            </div>
                          </td>

                        </tr>
                      ))}
                    </tbody>

                  </table>
                </div>
              )}
            </section>
          ) : (
              /* Other Pages */
            <section className={`rounded-2xl border p-8 ${panel}`}>

              <h3 className="text-xl font-bold">
                {activePage}
              </h3>
               <p className={`mt-3 ${muted}`}>
                This section is planned. We will implement its functionality
                in the next development steps.
              </p>
                <button
                onClick={() => setActivePage('Dashboard')}
                className="mt-5 bg-cyan-500 hover:bg-cyan-600 text-white rounded-xl px-5 py-3 text-sm transition"
              >
                Back to Dashboard
              </button>

            </section>
          )}                   


          {/* Footer */}
          <footer className={`text-center text-xs mt-8 ${muted}`}>
            Quantum-Safe Digital Vault · Secure storage for the future
          </footer>
        </main>
      </div>
    </div>
  )
}

export default App
