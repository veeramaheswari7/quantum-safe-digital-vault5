
import { useState, useEffect } from 'react'
import Login from './login.jsx'

const API_URL = 'http://127.0.0.1:8000'

// --------------------------------------------------
// ENCRYPTION STATUS
// --------------------------------------------------

function EncryptionStatus({ doc }) {
  const version = Number(doc.encryption_version)

  if (version === 3) {
    return <span className="text-emerald-400 font-medium">🔒 Quantum-Safe V3</span>
  }

  if (version === 2) {
    return <span className="text-cyan-400 font-medium">🔒 AES Encrypted V2</span>
  }

  if (version === 1) {
    return <span className="text-blue-400 font-medium">🔒 AES Encrypted V1</span>
  }

  return <span className="text-amber-400">Legacy / Unknown</span>
}

function SignatureStatus({ doc }) {
  if (
    Number(doc.encryption_version) === 3 &&
    doc.signature_algorithm === 'ML-DSA-65'
  ) {
    return <span className="text-emerald-400 text-xs font-semibold">✓ ML-DSA-65 Signed</span>
  }

  return <span className="text-slate-400 text-xs">Not available</span>
}

// --------------------------------------------------
// MAIN APP
// --------------------------------------------------

function App() {
  const [darkMode, setDarkMode] = useState(true)
  const [activePage, setActivePage] = useState('Dashboard')
  const [token, setToken] = useState(null)

  const [documents, setDocuments] = useState([])
  const [deletedDocuments, setDeletedDocuments] = useState([])
  const [selectedDocuments, setSelectedDocuments] = useState([])

  const [loadingDocuments, setLoadingDocuments] = useState(false)
  const [loadingTrash, setLoadingTrash] = useState(false)
  const [uploading, setUploading] = useState(false)

  const [selectedFile, setSelectedFile] = useState(null)
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedType, setSelectedType] = useState('All')

  const [documentError, setDocumentError] = useState('')
  const [documentMessage, setDocumentMessage] = useState('')

  // Vault password modal state
  const [showPasswordModal, setShowPasswordModal] = useState(false)
  const [vaultPassword, setVaultPassword] = useState('')
  const [passwordPurpose, setPasswordPurpose] = useState('')
  const [pendingDownloadDoc, setPendingDownloadDoc] = useState(null)

  // Account recovery state
  const [recoverySetupPassword, setRecoverySetupPassword] = useState('')
  const [recoverySetupLoading, setRecoverySetupLoading] = useState(false)
  const [accountRecoveryCode, setAccountRecoveryCode] = useState('')

  // --------------------------------------------------
  // NORMALIZE API DOCUMENT RESPONSE
  // --------------------------------------------------

  const normalizeDocuments = (data) => {
    if (Array.isArray(data)) return data
    if (Array.isArray(data?.documents)) return data.documents
    if (Array.isArray(data?.items)) return data.items
    return []
  }

  // --------------------------------------------------
  // LOAD DOCUMENTS
  // --------------------------------------------------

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
        throw new Error('Could not load documents.')
      }

      const data = await response.json()
      setDocuments(normalizeDocuments(data))
    } catch (error) {
      setDocumentError(error.message)
    } finally {
      setLoadingDocuments(false)
    }
  }

  // --------------------------------------------------
  // LOAD RECYCLE BIN
  // --------------------------------------------------

  const loadTrash = async () => {
    if (!token) return

    setLoadingTrash(true)

    try {
      const response = await fetch(`${API_URL}/api/documents/trash`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      })

      if (!response.ok) {
        throw new Error('Could not load Recycle Bin.')
      }

      const data = await response.json()
      setDeletedDocuments(normalizeDocuments(data))
    } catch (error) {
      setDocumentError(error.message)
    } finally {
      setLoadingTrash(false)
    }
  }

  useEffect(() => {
    if (token) {
      loadDocuments()
      loadTrash()
    }
  }, [token])

  // --------------------------------------------------
  // ACCOUNT RECOVERY SETUP
  // --------------------------------------------------

  const handleSetupAccountRecovery = async (event) => {
    event.preventDefault()

    if (!recoverySetupPassword.trim()) {
      setDocumentError('Please enter your current login password.')
      return
    }

    if (accountRecoveryCode) {
      const confirmed = window.confirm(
        'Generating a new account recovery code will invalidate your previous code. Have you saved your previous code? Continue?'
      )

      if (!confirmed) return
    } else {
      const confirmed = window.confirm(
        'Generate your account recovery code now? Save it securely because you will need it if you forget your login password.'
      )

      if (!confirmed) return
    }

    setRecoverySetupLoading(true)
    setDocumentError('')
    setDocumentMessage('')
    setAccountRecoveryCode('')

    try {
      const response = await fetch(
        `${API_URL}/api/auth/setup-account-recovery`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            current_password: recoverySetupPassword,
          }),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          data.detail || 'Could not set up account recovery.'
        )
      }

      if (!data.account_recovery_code) {
        throw new Error('The server did not return an account recovery code.')
      }

      setAccountRecoveryCode(data.account_recovery_code)
      setRecoverySetupPassword('')

      setDocumentMessage(
        'Account recovery code generated successfully. Save it securely now.'
      )
    } catch (error) {
      setDocumentError(error.message)
    } finally {
      setRecoverySetupLoading(false)
    }
  }

  // --------------------------------------------------
  // COPY ACCOUNT RECOVERY CODE
  // --------------------------------------------------

  const handleCopyRecoveryCode = async () => {
    try {
      await navigator.clipboard.writeText(accountRecoveryCode)
      setDocumentMessage('Account recovery code copied successfully.')
    } catch {
      setDocumentError(
        'Could not copy the code. Please select and copy it manually.'
      )
    }
  }

  // --------------------------------------------------
  // OPEN PASSWORD MODAL
  // --------------------------------------------------

  const openPasswordModal = (purpose, doc = null) => {
    setVaultPassword('')
    setPasswordPurpose(purpose)
    setPendingDownloadDoc(doc)
    setDocumentError('')
    setDocumentMessage('')
    setShowPasswordModal(true)
  }

  const closePasswordModal = () => {
    setShowPasswordModal(false)
    setVaultPassword('')
    setPasswordPurpose('')
    setPendingDownloadDoc(null)
  }

  // --------------------------------------------------
  // UPLOAD DOCUMENT
  // --------------------------------------------------

  const handleUpload = async (password) => {
    if (!selectedFile) {
      throw new Error('Please select a document first.')
    }

    setUploading(true)

    try {
      const formData = new FormData()
      formData.append('file', selectedFile)
      formData.append('vault_password', password)

      const response = await fetch(`${API_URL}/api/documents/upload`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: formData,
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Document upload failed.')
      }

      setDocumentMessage(
        `Document encrypted using ${data.encryption || 'V3'} and digitally signed using ${data.signature_algorithm || 'ML-DSA-65'}!`
      )

      setSelectedFile(null)

      const fileInput = document.getElementById('document-upload')
      if (fileInput) fileInput.value = ''

      await loadDocuments()
    } finally {
      setUploading(false)
    }
  }

  // --------------------------------------------------
  // DOWNLOAD DOCUMENT
  // --------------------------------------------------

  const handleDownload = async (doc, password) => {
    let response

    if (Number(doc.encryption_version) === 3) {
      response = await fetch(
        `${API_URL}/api/documents/${doc._id}/download`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            vault_password: password,
          }),
        }
      )
    } else {
      response = await fetch(
        `${API_URL}/api/documents/${doc._id}/download`,
        {
          method: 'GET',
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      )
    }

    if (!response.ok) {
      let message = 'Download failed.'

      try {
        const data = await response.json()
        message = data.detail || message
      } catch {
        // Use default message
      }

      throw new Error(message)
    }

    const blob = await response.blob()
    const downloadUrl = window.URL.createObjectURL(blob)

    const link = document.createElement('a')
    link.href = downloadUrl
    link.download = doc.original_filename || doc.title || 'document'

    document.body.appendChild(link)
    link.click()
    link.remove()

    window.setTimeout(() => {
      window.URL.revokeObjectURL(downloadUrl)
    }, 1000)

    if (Number(doc.encryption_version) === 3) {
      setDocumentMessage(
        'Document decrypted successfully! ML-DSA-65 digital signature verified.'
      )
    } else {
      setDocumentMessage('Document downloaded successfully.')
    }
  }

  // --------------------------------------------------
  // PASSWORD MODAL SUBMIT
  // --------------------------------------------------

  const handlePasswordSubmit = async () => {
    if (!vaultPassword.trim()) {
      setDocumentError('Please enter your vault password.')
      return
    }

    const password = vaultPassword
    const purpose = passwordPurpose
    const doc = pendingDownloadDoc

    closePasswordModal()

    try {
      if (purpose === 'upload') {
        await handleUpload(password)
      } else if (purpose === 'download' && doc) {
        await handleDownload(doc, password)
      }
    } catch (error) {
      setDocumentError(error.message)
    }
  }

  // --------------------------------------------------
  // SELECTION
  // --------------------------------------------------

  const handleSelectDocument = (id) => {
    setSelectedDocuments((previous) =>
      previous.includes(id)
        ? previous.filter((item) => item !== id)
        : [...previous, id]
    )
  }

  const filteredDocuments = documents.filter((doc) => {
    const search = searchTerm.toLowerCase().trim()

    const matchesSearch =
      (doc.title || '').toLowerCase().includes(search) ||
      (doc.original_filename || '').toLowerCase().includes(search)

    const fileType = (doc.file_type || '').toLowerCase().replace('.', '')
    const matchesType =
      selectedType === 'All' || fileType === selectedType.toLowerCase()

    return matchesSearch && matchesType
  })

  const handleSelectAll = () => {
    const ids = filteredDocuments.map((doc) => doc._id)

    const allSelected =
      ids.length > 0 &&
      ids.every((id) => selectedDocuments.includes(id))

    setSelectedDocuments((previous) =>
      allSelected
        ? previous.filter((id) => !ids.includes(id))
        : [...new Set([...previous, ...ids])]
    )
  }

  // --------------------------------------------------
  // BULK DELETE
  // --------------------------------------------------

  const handleBulkDelete = async () => {
    if (selectedDocuments.length === 0) return

    if (!window.confirm('Move selected documents to Recycle Bin?')) return

    try {
      const results = await Promise.all(
        selectedDocuments.map((id) =>
          fetch(`${API_URL}/api/documents/${id}`, {
            method: 'DELETE',
            headers: {
              Authorization: `Bearer ${token}`,
            },
          })
        )
      )

      if (results.some((result) => !result.ok)) {
        throw new Error('Some documents could not be deleted.')
      }

      setSelectedDocuments([])
      await loadDocuments()
      await loadTrash()

      setDocumentMessage('Documents moved to Recycle Bin.')
    } catch (error) {
      setDocumentError(error.message)
    }
  }

  // --------------------------------------------------
  // RESTORE DOCUMENT
  // --------------------------------------------------

  const handleRestore = async (id) => {
    try {
      const response = await fetch(
        `${API_URL}/api/documents/${id}/restore`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Restore failed.')
      }

      setDocumentMessage('Document restored successfully.')
      await loadDocuments()
      await loadTrash()
    } catch (error) {
      setDocumentError(error.message)
    }
  }

  // --------------------------------------------------
  // PERMANENT DELETE
  // --------------------------------------------------

  const handlePermanentDelete = async (id) => {
    if (!window.confirm('Permanently delete this document?')) return

    try {
      const response = await fetch(
        `${API_URL}/api/documents/trash/${id}`,
        {
          method: 'DELETE',
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Permanent deletion failed.')
      }

      setDocumentMessage('Document permanently deleted.')
      await loadTrash()
    } catch (error) {
      setDocumentError(error.message)
    }
  }

  // --------------------------------------------------
  // THEME
  // --------------------------------------------------

  const bg = darkMode
    ? 'bg-[#0b1120] text-white'
    : 'bg-slate-100 text-slate-900'

  const panel = darkMode
    ? 'bg-[#151f32] border-slate-700'
    : 'bg-white border-slate-200'

  const muted = darkMode ? 'text-slate-400' : 'text-slate-500'

  const inputStyle = darkMode
    ? 'bg-slate-800 border-slate-700 text-white'
    : 'bg-white border-slate-300 text-slate-900'

  const navigation = [
    { name: 'Dashboard', icon: '▦' },
    { name: 'My Documents', icon: '▤' },
    { name: 'Recycle Bin', icon: '🗑' },
    { name: 'Security Center', icon: '⬡' },
    { name: 'Key Management', icon: '⚿' },
    { name: 'Activity Logs', icon: '◷' },
    { name: 'Settings', icon: '⚙' },
  ]

  // --------------------------------------------------
  // LOGIN
  // --------------------------------------------------

  if (!token) {
    return (
      <Login
        onLogin={(accessToken) => setToken(accessToken)}
        onShowRegister={() => alert('Registration page will be added next.')}
      />
    )
  }

  // --------------------------------------------------
  // MAIN UI
  // --------------------------------------------------

  return (
    <div className={`min-h-screen ${bg}`}>
      <div className="flex min-h-screen">

        {/* SIDEBAR */}

        <aside className={`hidden md:flex w-64 shrink-0 flex-col border-r ${panel} p-5`}>
          <div className="mb-10">
            <h1 className="text-xl font-bold text-cyan-400">
              ◈ Quantum Vault
            </h1>
            <p className={`text-xs mt-1 ${muted}`}>
              Secure Digital Storage
            </p>
          </div>

          <p className={`text-xs uppercase tracking-widest mb-4 ${muted}`}>
            Workspace
          </p>

          <nav className="flex flex-col gap-2">
            {navigation.map((item) => (
              <button
                key={item.name}
                onClick={() => {
                  setActivePage(item.name)
                  setDocumentError('')
                  setDocumentMessage('')
                }}
                className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm text-left ${
                  activePage === item.name
                    ? 'bg-cyan-500 text-white'
                    : 'hover:bg-slate-800'
                }`}
              >
                <span>{item.icon}</span>
                {item.name}
              </button>
            ))}
          </nav>

          <div className={`mt-auto rounded-xl border p-4 ${panel}`}>
            <p className="text-cyan-400 font-semibold">Quantum-ready vision</p>
            <p className={`text-xs mt-2 ${muted}`}>
              Protecting your important digital documents.
            </p>
          </div>
        </aside>

        {/* MAIN CONTENT */}

        <main className="flex-1 min-w-0 p-5 md:p-8">

          {/* HEADER */}

          <header className="flex flex-wrap items-center justify-between gap-4 mb-8">
            <div>
              <p className={`text-sm ${muted}`}>
                Workspace / {activePage}
              </p>
              <h2 className="text-3xl font-bold mt-1">{activePage}</h2>
            </div>

            <button
              onClick={() => setDarkMode(!darkMode)}
              className={`rounded-xl border px-4 py-2 ${panel}`}
            >
              {darkMode ? '☀ Light Mode' : '☾ Dark Mode'}
            </button>
          </header>

          {/* GLOBAL MESSAGES */}

          {documentError && (
            <div className="mb-5 rounded-xl bg-red-500/10 border border-red-500/30 p-4 text-red-400 text-sm">
              {documentError}
            </div>
          )}

          {documentMessage && (
            <div className="mb-5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-4 text-emerald-400 text-sm">
              {documentMessage}
            </div>
          )}

          {/* DASHBOARD */}

          {activePage === 'Dashboard' && (
            <>
              <section className={`rounded-2xl border p-6 md:p-8 mb-7 ${panel}`}>
                <p className="text-cyan-400 text-sm font-semibold mb-3">
                  YOUR SECURE DIGITAL SPACE
                </p>

                <h3 className="text-3xl font-bold">
                  Welcome to your Digital Vault
                </h3>

                <p className={`mt-3 text-sm max-w-xl ${muted}`}>
                  Store, organize and protect your important documents
                  using a future-focused quantum-safe security architecture.
                </p>

                <button
                  onClick={() => setActivePage('My Documents')}
                  className="mt-5 rounded-xl bg-cyan-500 hover:bg-cyan-600 px-5 py-3 text-white font-semibold"
                >
                  Explore Documents →
                </button>
              </section>

              <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-7">
                {[
                  ['Total Documents', documents.length],
                  [
                    'Storage Used',
                    `${(documents.reduce((total, doc) => total + (doc.file_size || 0), 0) / (1024 * 1024)).toFixed(2)} MB`,
                  ],
                  ['Security Status', 'V3 Enabled'],
                  ['Digital Signatures', documents.filter((doc) => doc.signature_algorithm === 'ML-DSA-65').length],
                ].map(([label, value]) => (
                  <div key={label} className={`rounded-2xl border p-5 ${panel}`}>
                    <p className={`text-sm ${muted}`}>{label}</p>
                    <h3 className="text-2xl font-bold mt-4">{value}</h3>
                  </div>
                ))}
              </section>

              <section className={`rounded-2xl border p-6 ${panel}`}>
                <h3 className="font-bold text-lg mb-4">Recent Documents</h3>

                {documents.length === 0 ? (
                  <p className={muted}>No documents found.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm text-left">
                      <thead className={muted}>
                        <tr>
                          <th className="py-3 px-3">Document</th>
                          <th className="py-3 px-3">Encryption</th>
                          <th className="py-3 px-3">Signature</th>
                        </tr>
                      </thead>
                      <tbody>
                        {documents.slice(0, 5).map((doc) => (
                          <tr key={doc._id} className="border-t border-slate-500/20">
                            <td className="py-4 px-3">{doc.title || doc.original_filename}</td>
                            <td className="py-4 px-3"><EncryptionStatus doc={doc} /></td>
                            <td className="py-4 px-3"><SignatureStatus doc={doc} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            </>
          )}

          {/* MY DOCUMENTS */}

          {activePage === 'My Documents' && (
            <section className={`rounded-2xl border p-6 ${panel}`}>
              <h3 className="text-xl font-bold mb-2">My Documents</h3>
              <p className={`text-sm mb-6 ${muted}`}>
                Upload, encrypt, digitally sign and manage your documents.
              </p>

              <div className="rounded-xl border border-dashed border-slate-500 p-6 mb-6">
                <input
                  id="document-upload"
                  type="file"
                  accept=".pdf,.docx,.png,.jpg,.jpeg"
                  onChange={(event) => {
                    setSelectedFile(event.target.files?.[0] || null)
                    setDocumentError('')
                    setDocumentMessage('')
                  }}
                  className="block w-full text-sm mb-4"
                />

                {selectedFile && (
                  <p className={`text-sm mb-3 ${muted}`}>
                    Selected: {selectedFile.name}
                  </p>
                )}

                <button
                  onClick={() => openPasswordModal('upload')}
                  disabled={!selectedFile || uploading}
                  className="rounded-xl bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 px-5 py-3 text-white font-semibold"
                >
                  {uploading ? 'Uploading...' : 'Upload, Sign & Encrypt'}
                </button>

                <p className={`text-xs mt-3 ${muted}`}>
                  Uses ML-KEM-768, HKDF-SHA256, AES-256-GCM and ML-DSA-65.
                </p>
              </div>

              <div className="flex flex-col lg:flex-row gap-3 justify-between mb-5">
                <input
                  type="text"
                  placeholder="Search documents..."
                  value={searchTerm}
                  onChange={(event) => setSearchTerm(event.target.value)}
                  className={`rounded-xl border px-4 py-3 text-sm ${inputStyle}`}
                />

                <div className="flex flex-wrap gap-3">
                  <select
                    value={selectedType}
                    onChange={(event) => setSelectedType(event.target.value)}
                    className={`rounded-xl border px-4 py-3 text-sm ${inputStyle}`}
                  >
                    <option value="All">All Types</option>
                    <option value="pdf">PDF</option>
                    <option value="docx">DOCX</option>
                    <option value="png">PNG</option>
                    <option value="jpg">JPG</option>
                    <option value="jpeg">JPEG</option>
                  </select>

                  <button
                    onClick={loadDocuments}
                    className="rounded-xl border border-cyan-500 text-cyan-400 px-4 py-2"
                  >
                    ↻ Refresh
                  </button>

                  <button
                    onClick={handleBulkDelete}
                    disabled={!selectedDocuments.length}
                    className="rounded-xl bg-red-600 disabled:opacity-40 px-4 py-2 text-white"
                  >
                    Delete Selected ({selectedDocuments.length})
                  </button>
                </div>
              </div>

              <p className={`text-xs mb-3 ${muted}`}>
                Showing {filteredDocuments.length} of {documents.length} documents
              </p>

              {loadingDocuments ? (
                <p className={muted}>Loading documents...</p>
              ) : filteredDocuments.length === 0 ? (
                <p className={muted}>No matching documents found.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className={muted}>
                      <tr>
                        <th className="p-3">
                          <input
                            type="checkbox"
                            checked={
                              filteredDocuments.length > 0 &&
                              filteredDocuments.every((doc) =>
                                selectedDocuments.includes(doc._id)
                              )
                            }
                            onChange={handleSelectAll}
                          />
                        </th>
                        <th className="p-3">Document</th>
                        <th className="p-3">Type</th>
                        <th className="p-3">Encryption</th>
                        <th className="p-3">Signature</th>
                        <th className="p-3">Size</th>
                        <th className="p-3">Action</th>
                      </tr>
                    </thead>

                    <tbody>
                      {filteredDocuments.map((doc) => (
                        <tr key={doc._id} className="border-t border-slate-500/20">
                          <td className="p-3">
                            <input
                              type="checkbox"
                              checked={selectedDocuments.includes(doc._id)}
                              onChange={() => handleSelectDocument(doc._id)}
                            />
                          </td>

                          <td className="p-3 font-medium">
                            {doc.title || doc.original_filename || 'Untitled'}
                          </td>

                          <td className="p-3 uppercase">
                            {(doc.file_type || '').replace('.', '')}
                          </td>

                          <td className="p-3">
                            <EncryptionStatus doc={doc} />
                          </td>

                          <td className="p-3">
                            <SignatureStatus doc={doc} />
                          </td>

                          <td className="p-3">
                            {((doc.file_size || 0) / (1024 * 1024)).toFixed(2)} MB
                          </td>

                          <td className="p-3">
                            <button
                              onClick={() => {
                                if (Number(doc.encryption_version) === 3) {
                                  openPasswordModal('download', doc)
                                } else {
                                  handleDownload(doc, '')
                                    .catch((error) => setDocumentError(error.message))
                                }
                              }}
                              className="rounded-lg bg-cyan-500 hover:bg-cyan-600 px-3 py-2 text-white text-xs"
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
          )}

          {/* RECYCLE BIN */}

          {activePage === 'Recycle Bin' && (
            <section className={`rounded-2xl border p-6 ${panel}`}>
              <h3 className="text-xl font-bold mb-5">Recycle Bin</h3>

              {loadingTrash ? (
                <p className={muted}>Loading deleted documents...</p>
              ) : deletedDocuments.length === 0 ? (
                <p className={muted}>Your Recycle Bin is empty.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className={muted}>
                      <tr>
                        <th className="p-3">Document</th>
                        <th className="p-3">Type</th>
                        <th className="p-3">Actions</th>
                      </tr>
                    </thead>

                    <tbody>
                      {deletedDocuments.map((doc) => (
                        <tr key={doc._id} className="border-t border-slate-500/20">
                          <td className="p-3">
                            {doc.title || doc.original_filename}
                          </td>

                          <td className="p-3 uppercase">
                            {(doc.file_type || '').replace('.', '')}
                          </td>

                          <td className="p-3">
                            <div className="flex gap-2">
                              <button
                                onClick={() => handleRestore(doc._id)}
                                className="rounded-lg bg-emerald-600 px-3 py-2 text-white text-xs"
                              >
                                Restore
                              </button>

                              <button
                                onClick={() => handlePermanentDelete(doc._id)}
                                className="rounded-lg bg-red-600 px-3 py-2 text-white text-xs"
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
          )}

          {/* SETTINGS - ACCOUNT RECOVERY */}

          {activePage === 'Settings' && (
            <section className={`rounded-2xl border p-6 md:p-8 ${panel}`}>
              <div className="mb-7">
                <h3 className="text-xl font-bold">Account Recovery Settings</h3>
                <p className={`mt-2 text-sm ${muted}`}>
                  Configure a recovery code to regain access if you forget your login password.
                </p>
              </div>

              <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/5 p-5 mb-6">
                <h4 className="font-semibold text-cyan-400 mb-2">
                  What is an Account Recovery Code?
                </h4>

                <p className={`text-sm leading-6 ${muted}`}>
                  Your account recovery code is a special secret that allows you
                  to reset your account login password if you cannot sign in.
                  It is different from your Vault Recovery Code, which is used
                  for vault-related recovery.
                </p>
              </div>

              <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-5 mb-6">
                <h4 className="font-semibold text-amber-400 mb-2">
                  Important Security Warning
                </h4>

                <ul className={`list-disc pl-5 text-sm space-y-2 ${muted}`}>
                  <li>Keep your account recovery code private.</li>
                  <li>Store it in a secure location.</li>
                  <li>Do not share it with anyone.</li>
                  <li>Generating a new code invalidates your previous code.</li>
                  <li>The code is displayed here only after successful generation.</li>
                </ul>
              </div>

              <form onSubmit={handleSetupAccountRecovery}>
                <label className="block text-sm font-medium mb-2">
                  Current Login Password
                </label>

                <input
                  type="password"
                  value={recoverySetupPassword}
                  onChange={(event) => setRecoverySetupPassword(event.target.value)}
                  placeholder="Enter your current login password"
                  autoComplete="current-password"
                  required
                  className={`w-full max-w-lg rounded-xl border px-4 py-3 outline-none focus:ring-2 focus:ring-cyan-500 ${inputStyle}`}
                />

                <p className={`text-xs mt-2 mb-5 ${muted}`}>
                  Enter your account login password, not your vault password.
                </p>

                <button
                  type="submit"
                  disabled={recoverySetupLoading || !recoverySetupPassword.trim()}
                  className="rounded-xl bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 px-5 py-3 text-white font-semibold"
                >
                  {recoverySetupLoading
                    ? 'Generating Recovery Code...'
                    : accountRecoveryCode
                      ? 'Generate New Recovery Code'
                      : 'Set Up Account Recovery'}
                </button>
              </form>

              {accountRecoveryCode && (
                <div className="mt-8 rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-5">
                  <h4 className="font-semibold text-emerald-400 mb-3">
                    Your Account Recovery Code
                  </h4>

                  <p className={`text-sm mb-4 ${muted}`}>
                    Save this code securely before leaving this page.
                  </p>

                  <div className="rounded-lg border border-slate-500/30 bg-black/20 p-4 break-all font-mono text-sm select-all">
                    {accountRecoveryCode}
                  </div>

                  <button
                    type="button"
                    onClick={handleCopyRecoveryCode}
                    className="mt-4 rounded-xl bg-emerald-600 hover:bg-emerald-700 px-5 py-3 text-white font-semibold"
                  >
                    Copy Recovery Code
                  </button>
                </div>
              )}
            </section>
          )}

          {/* OTHER PAGES */}

          {!['Dashboard', 'My Documents', 'Recycle Bin', 'Settings'].includes(activePage) && (
            <section className={`rounded-2xl border p-8 ${panel}`}>
              <h3 className="text-xl font-bold">{activePage}</h3>
              <p className={`mt-3 ${muted}`}>
                This section will be implemented in a future development step.
              </p>
              <button
                onClick={() => setActivePage('Dashboard')}
                className="mt-5 rounded-xl bg-cyan-500 px-5 py-3 text-white"
              >
                Back to Dashboard
              </button>
            </section>
          )}

          <footer className={`text-center text-xs mt-8 ${muted}`}>
            Quantum-Safe Digital Vault · Secure storage for the future
          </footer>
        </main>
      </div>

      {/* --------------------------------------------------
          MASKED VAULT PASSWORD MODAL
      -------------------------------------------------- */}

      {showPasswordModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-700 p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-bold text-white">
                Vault Password
              </h2>

              <button
                onClick={closePasswordModal}
                className="text-slate-400 hover:text-white text-2xl"
                aria-label="Close password dialog"
              >
                ×
              </button>
            </div>

            <p className="text-sm text-slate-400 mb-5">
              {passwordPurpose === 'upload'
                ? 'Enter your vault password to encrypt and digitally sign this document.'
                : 'Enter your vault password to decrypt and verify this document.'}
            </p>

            <form
              onSubmit={(event) => {
                event.preventDefault()
                handlePasswordSubmit()
              }}
            >
              <input
                type="password"
                value={vaultPassword}
                onChange={(event) => setVaultPassword(event.target.value)}
                placeholder="Enter your vault password"
                autoComplete="current-password"
                autoFocus
                className="w-full rounded-xl bg-slate-800 border border-slate-600 px-4 py-3 text-white outline-none focus:ring-2 focus:ring-cyan-500"
              />

              <div className="flex justify-end gap-3 mt-5">
                <button
                  type="button"
                  onClick={closePasswordModal}
                  className="px-4 py-2 rounded-lg bg-slate-700 hover:bg-slate-600 text-white"
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  disabled={!vaultPassword.trim() || uploading}
                  className="px-5 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 text-white font-semibold"
                >
                  {uploading ? 'Please wait...' : 'Continue'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export default App
