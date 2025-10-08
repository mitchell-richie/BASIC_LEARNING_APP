import React, { useState } from 'react';
import axios from 'axios';
import './FileUpload.css';

const API_URL = 'http://localhost:5000/api';

function FileUpload({ onUploadSuccess, previewRows = 20 }) {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);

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
    setUploadResult(null);
    
    // Validate file type
    const validTypes = [
      'text/csv',
      'application/vnd.ms-excel',
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    ];
    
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
  };

  const handleUpload = async () => {
    if (!file) {
      setError('Please select a file first');
      return;
    }

    setUploading(true);
    setError('');

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await axios.post(`${API_URL}/upload?preview_rows=${previewRows}`,
        formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        onUploadProgress: (progressEvent) => {
          const percentCompleted = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          console.log(`Upload Progress: ${percentCompleted}%`);
        },
      });

      setUploadResult(response.data.data);
      setFile(null);
      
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
  };

  return (
    <div className="file-upload-container">
      <h2>📤 Upload Data File</h2>
      
      {!uploadResult ? (
        <>
          <div 
            className={`drop-zone ${dragActive ? 'drag-active' : ''}`}
            onD ragEnter={handleDrag}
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
                  disabled={uploading}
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
        <div className="upload-success">
          <h3>✅ Upload Successful!</h3>
          
          <div className="upload-summary">
            <p><strong>Filename:</strong> {uploadResult.filename}</p>
            <p><strong>Type:</strong> {uploadResult.file_type.toUpperCase()}</p>
            <p><strong>Rows:</strong> {uploadResult.rows}</p>
            <p><strong>Columns:</strong> {uploadResult.columns.join(', ')}</p>
          </div>

          {uploadResult.preview && (
            <div className="data-preview">
              <h4>Preview (First {previewRows} rows):</h4>
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      {uploadResult.columns.map((col, idx) => (
                        <th key={idx}>{col}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {uploadResult.preview.map((row, idx) => (
                      <tr key={idx}>
                        {uploadResult.columns.map((col, colIdx) => (
                          <td key={colIdx}>
                            {row[col]?.toString() || ''}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <button onClick={resetUpload} className="new-upload-button">
            Upload Another File
          </button>
        </div>
      )}
    </div>
  );
}

export default FileUpload;