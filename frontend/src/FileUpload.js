import React, { useState } from 'react';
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
  
  // New state for preview
  const [filePreview, setFilePreview] = useState(null);
  const [startRow, setStartRow] = useState(1); // Row to start import from (1-indexed)
  const [allRows, setAllRows] = useState([]); // All rows from file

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
          previewRows: rows.slice(0, previewRows) // Show first N rows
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

    setUploading(true);
    setError('');

    const formData = new FormData();
    formData.append('file', file);
    formData.append('start_row', startRow); // Send selected starting row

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

      setUploadResult(response.data.data);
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
  };

  return (
    <div className="file-upload-container">
      <h2>📤 Upload Data File</h2>
      
      {!uploadResult ? (
        <>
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
            <>
              {/* File Preview */}
              <div className="file-preview-section">
                <div className="preview-header">
                  <h3>📋 File Preview</h3>
                  <p className="preview-info">
                    {filePreview.filename} - {filePreview.totalRows} rows
                  </p>
                </div>

                {error && <div className="error-message">{error}</div>}

                {/* Start Row Selection */}
                <div className="start-row-selector">
                  <label htmlFor="start-row-input">
                    Start import from row:
                    <span className="row-number-hint">
                      (The selected row will become your column headers)
                    </span>
                  </label>
                  <div className="row-input-group">
                    <input
                      id="start-row-input"
                      type="number"
                      min="1"
                      max={filePreview.totalRows + 1}
                      value={startRow}
                      onChange={(e) => {
                        const value = Math.max(1, Math.min(
                          filePreview.totalRows + 1,
                          parseInt(e.target.value) || 1
                        ));
                        setStartRow(value);
                      }}
                      className="row-input"
                    />
                    <div className="row-info">
                      {startRow === 1 ? (
                        <span className="info-text">Starting from header row</span>
                      ) : startRow === 2 ? (
                        <span className="info-text">Starting from first data row</span>
                      ) : (
                        <span className="info-text">
                          Skipping {startRow - 2} rows, importing {filePreview.totalRows - startRow + 2} rows
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                {/* Table Preview */}
                <div className="data-preview">
                  <h4>Preview (First {PREVIEW_ROWS} rows):</h4>
                  <div className="table-wrapper">
                    <table>
                      <thead>
                        <tr>
                          <th className="row-number-col">#</th>
                          {filePreview.columns.map((col, idx) => (
                            <th key={idx}>{col}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {filePreview.previewRows.map((row, idx) => {
                          const rowNum = idx + 2; // Account for header
                          const isHeader = rowNum === 1;
                          const isSkipped = rowNum < startRow;
                          
                          return (
                            <tr 
                              key={idx} 
                              className={`
                                ${isHeader ? 'header-row' : ''} 
                                ${isSkipped ? 'skipped-row' : ''}
                                ${rowNum === startRow ? 'start-row' : ''}
                              `}
                            >
                              <td className="row-number-col">
                                {rowNum}
                                {rowNum === startRow && <span className="start-marker">← Start</span>}
                              </td>
                              {filePreview.columns.map((col, colIdx) => (
                                <td key={colIdx}>
                                  {row[col]?.toString() || ''}
                                </td>
                              ))}
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="preview-actions">
                  <button
                    onClick={handleUpload}
                    disabled={uploading}
                    className="upload-button"
                  >
                    {uploading ? 'Uploading...' : 'Upload File'}
                  </button>
                  <button
                    onClick={() => {
                      setFile(null);
                      setFilePreview(null);
                      setStartRow(1);
                    }}
                    disabled={uploading}
                    className="cancel-button"
                  >
                    Select Different File
                  </button>
                </div>
              </div>
            </>
          )}
        </>
      ) : (
        // Upload Success
        <div className="upload-success">
          <h3>✅ Upload Successful!</h3>
          
          <div className="upload-summary">
            <p><strong>Filename:</strong> {uploadResult.filename}</p>
            <p><strong>Type:</strong> {uploadResult.file_type.toUpperCase()}</p>
            <p><strong>Rows Imported:</strong> {uploadResult.rows}</p>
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