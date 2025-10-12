import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './FileUpload.css';

const API_URL = 'http://localhost:5000/api';
const PREVIEW_ROWS = 20;

function FileUpload({ onUploadSuccess, previewRows = 20 }) {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  
  // Account selection states
  const [accounts, setAccounts] = useState([]);
  const [selectedAccount, setSelectedAccount] = useState('');
  const [showNewAccountInput, setShowNewAccountInput] = useState(false);
  const [newAccountName, setNewAccountName] = useState('');
  const [newAccountType, setNewAccountType] = useState('');
  const [loadingAccounts, setLoadingAccounts] = useState(false);
  
  // Preview states
  const [filePreview, setFilePreview] = useState(null);
  const [startRow, setStartRow] = useState(1);
  const [allRows, setAllRows] = useState([]);

  // Fetch accounts on component mount
  useEffect(() => {
    fetchAccounts();
  }, []);

  const fetchAccounts = async () => {
    setLoadingAccounts(true);
    try {
      const response = await axios.get(`${API_URL}/accounts`);
      setAccounts(response.data.accounts || []);
      
      // Auto-select first account if available
      if (response.data.accounts && response.data.accounts.length > 0) {
        setSelectedAccount(response.data.accounts[0].id);
      }
    } catch (err) {
      console.error('Failed to fetch accounts:', err);
      // Don't show error to user, just log it
    } finally {
      setLoadingAccounts(false);
    }
  };

  const handleCreateAccount = async () => {
    if (!newAccountName.trim()) {
      setError('Please enter an account name');
      return;
    }

    try {
      const response = await axios.post(`${API_URL}/accounts`, {
        name: newAccountName.trim(),
        account_type: newAccountType.trim() || null
      });

      const newAccount = response.data.account;
      
      // Add to accounts list and select it
      setAccounts([...accounts, newAccount]);
      setSelectedAccount(newAccount.id);
      
      // Reset new account form
      setShowNewAccountInput(false);
      setNewAccountName('');
      setNewAccountType('');
      setError('');
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to create account');
    }
  };

  const handleAccountChange = (value) => {
    if (value === 'new') {
      setShowNewAccountInput(true);
      setSelectedAccount('');
    } else {
      setShowNewAccountInput(false);
      setSelectedAccount(value);
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileSelect = (e) => {
    if (e.target.files && e.target.files[0]) {
      handleFile(e.target.files[0]);
    }
  };

  const handleFile = (selectedFile) => {
    setError('');
    setFilePreview(null);
    setStartRow(1);
    
    // Validate file type
    const fileExtension = selectedFile.name.split('.').pop().toLowerCase();
    const validExtensions = ['csv', 'xls', 'xlsx'];
    
    if (!validExtensions.includes(fileExtension)) {
      setError('Please select a CSV or Excel file');
      return;
    }
    
    // Validate file size (10MB limit)
    if (selectedFile.size > 10 * 1024 * 1024) {
      setError('File size must be less than 10MB');
      return;
    }
    
    setFile(selectedFile);
    
    // Read file locally for preview
    readFilePreview(selectedFile, fileExtension);
  };

  const readFilePreview = (selectedFile, fileExtension) => {
    const reader = new FileReader();
    
    reader.onload = (e) => {
      try {
        let rows = [];
        let columns = [];

        if (fileExtension === 'csv') {
          // Parse CSV
          const csv = e.target.result;
          const lines = csv.split('\n').filter(line => line.trim());
          
          if (lines.length === 0) {
            setError('File is empty');
            return;
          }

          // Parse header
          columns = lines[0].split(',').map(col => col.trim());

          // Parse data rows
          rows = lines.slice(1).map((line, idx) => {
            const values = line.split(',').map(val => val.trim());
            const row = {};
            columns.forEach((col, colIdx) => {
              row[col] = values[colIdx] || '';
            });
            row._rowNumber = idx + 2; // 1-indexed + header
            return row;
          });
        } else {
          // For Excel files, show a message
          setError('Excel files will be previewed after upload. Please upload to continue.');
          return;
        }

        setAllRows(rows);
        setFilePreview({
          filename: selectedFile.name,
          fileExtension,
          columns,
          totalRows: rows.length,
          previewRows: rows.slice(0, previewRows)
        });
      } catch (err) {
        setError(`Error reading file: ${err.message}`);
      }
    };

    reader.onerror = () => {
      setError('Failed to read file');
    };

    reader.readAsText(selectedFile);
  };

  const handleUpload = async () => {
    if (!file) {
      setError('Please select a file first');
      return;
    }

    // Check if account is selected (unless creating new one)
    if (!selectedAccount && !showNewAccountInput) {
      setError('Please select an account for this statement');
      return;
    }

    // If creating new account, create it first
    if (showNewAccountInput && newAccountName.trim()) {
      await handleCreateAccount();
      // After creating, selectedAccount will be set
      if (!selectedAccount) {
        return; // Account creation failed
      }
    }

    if (!selectedAccount) {
      setError('Please select an account for this statement');
      return;
    }

    setUploading(true);
    setError('');

    const formData = new FormData();
    formData.append('file', file);
    formData.append('start_row', startRow);
    formData.append('account_id', selectedAccount); // Include account ID

    try {
      const response = await axios.post(
        `${API_URL}/upload?preview_rows=${previewRows}`,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
          onUploadProgress: (progressEvent) => {
            const percentCompleted = Math.round(
              (progressEvent.loaded * 100) / progressEvent.total
            );
            console.log(`Upload Progress: ${percentCompleted}%`);
          },
        }
      );

      setUploadResult({
        ...response.data.data,
        accountName: accounts.find(a => a.id === parseInt(selectedAccount))?.name
      });
      setFile(null);
      setFilePreview(null);
      
      if (onUploadSuccess) {
        onUploadSuccess(response.data.data);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to upload file');
      console.error('Upload error:', err);
    } finally {
      setUploading(false);
    }
  };

  const resetUpload = () => {
    setFile(null);
    setError('');
    setUploadResult(null);
    setFilePreview(null);
    setStartRow(1);
    // Don't reset account selection
  };

  return (
    <div className="file-upload-container">
      <h2>📤 Upload Bank Statement</h2>
      
      {!uploadResult ? (
        <>
          {/* Account Selection */}
          <div className="account-selector-section">
            <h3>Select Account</h3>
            
            {!showNewAccountInput ? (
              <div className="account-selector">
                <select
                  value={selectedAccount}
                  onChange={(e) => handleAccountChange(e.target.value)}
                  className="account-select"
                  disabled={loadingAccounts}
                >
                  {loadingAccounts ? (
                    <option value="">Loading accounts...</option>
                  ) : accounts.length === 0 ? (
                    <option value="">No accounts found</option>
                  ) : (
                    <>
                      <option value="">Select an account...</option>
                      {accounts.map(account => (
                        <option key={account.id} value={account.id}>
                          {account.name}
                          {account.account_type && ` (${account.account_type})`}
                        </option>
                      ))}
                    </>
                  )}
                  <option value="new">➕ Add New Account</option>
                </select>
              </div>
            ) : (
              <div className="new-account-form">
                <div className="form-row">
                  <input
                    type="text"
                    placeholder="Account name (required)"
                    value={newAccountName}
                    onChange={(e) => setNewAccountName(e.target.value)}
                    className="account-input"
                    autoFocus
                  />
                  <input
                    type="text"
                    placeholder="Account type (optional)"
                    value={newAccountType}
                    onChange={(e) => setNewAccountType(e.target.value)}
                    className="account-type-input"
                  />
                </div>
                <div className="form-actions">
                  <button
                    onClick={handleCreateAccount}
                    className="save-account-btn"
                    disabled={!newAccountName.trim()}
                  >
                    Create Account
                  </button>
                  <button
                    onClick={() => {
                      setShowNewAccountInput(false);
                      setNewAccountName('');
                      setNewAccountType('');
                      setError('');
                    }}
                    className="cancel-account-btn"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* File Selection or Preview */}
          {!filePreview ? (
            <>
              {/* File Drop Zone */}
              <div 
                className={`drop-zone ${dragActive ? 'drag-active' : ''}`}
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
              >
                <input
                  type="file"
                  id="file-input"
                  accept=".csv,.xls,.xlsx"
                  onChange={handleFileSelect}
                  disabled={uploading}
                  style={{ display: 'none' }}
                />
                
                <label htmlFor="file-input" className="file-label">
                  {file ? (
                    <div className="selected-file">
                      <span className="file-icon">📄</span>
                      <span className="file-name">{file.name}</span>
                      <span className="file-size">
                        ({(file.size / 1024).toFixed(2)} KB)
                      </span>
                    </div>
                  ) : (
                    <div className="upload-prompt">
                      <span className="upload-icon">📁</span>
                      <p>Drag and drop a file here, or click to select</p>
                      <p className="file-types">Supports: CSV, XLS, XLSX</p>
                    </div>
                  )}
                </label>
              </div>

              {error && <div className="error-message">{error}</div>}

              <div className="upload-actions">
                {file && (
                  <>
                    <button
                      onClick={handleUpload}
                      disabled={uploading || (!selectedAccount && !showNewAccountInput)}
                      className="upload-button"
                    >
                      {uploading ? 'Uploading...' : 'Upload File'}
                    </button>
                    <button
                      onClick={() => setFile(null)}
                      disabled={uploading}
                      className="cancel-button"
                    >
                      Cancel
                    </button>
                  </>
                )}
              </div>
            </>
          ) : (
            <>
              {/* File Preview - Rest of your existing preview code */}
              {/* ... (keep all existing preview code) ... */}
            </>
          )}
        </>
      ) : (
        // Upload Success
        <div className="upload-success">
          <h3>✅ Upload Successful!</h3>
          
          <div className="upload-summary">
            <p><strong>Account:</strong> {uploadResult.accountName}</p>
            <p><strong>Filename:</strong> {uploadResult.filename}</p>
            <p><strong>Type:</strong> {uploadResult.file_type?.toUpperCase()}</p>
            <p><strong>Rows Imported:</strong> {uploadResult.rows}</p>
            <p><strong>Columns:</strong> {uploadResult.columns?.join(', ')}</p>
          </div>

          {/* ... (keep rest of success display) ... */}

          <button onClick={resetUpload} className="new-upload-button">
            Upload Another File
          </button>
        </div>
      )}
    </div>
  );
}

export default FileUpload;