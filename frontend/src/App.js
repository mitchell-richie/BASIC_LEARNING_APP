import React, { useState, useEffect } from 'react';
import axios from 'axios';
import FileUpload from './FileUpload';
import './App.css';

const API_URL = 'http://localhost:5000/api';

function App() {
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [activeTab, setActiveTab] = useState('messages'); // 'messages' or 'upload'

  // Fetch messages when component loads
  useEffect(() => {
    fetchMessages();
  }, []);

  // Get all messages from backend
  const fetchMessages = async () => {
    try {
      setLoading(true);
      const response = await axios.get(`${API_URL}/messages`);
      setMessages(response.data.messages);
      setError('');
    } catch (err) {
      setError('Failed to load messages');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  // Add new message
  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!inputText.trim()) {
      setError('Please enter some text');
      return;
    }

    try {
      setLoading(true);
      await axios.post(`${API_URL}/messages`, {
        text: inputText
      });
      
      setInputText(''); // Clear input
      setError('');
      fetchMessages(); // Refresh list
    } catch (err) {
      setError('Failed to add message');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  // Delete message
  const handleDelete = async (id) => {
    try {
      setLoading(true);
      await axios.delete(`${API_URL}/messages/${id}`);
      fetchMessages(); // Refresh list
    } catch (err) {
      setError('Failed to delete message');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleUploadSuccess = (uploadData) => {
    console.log('File uploaded:', uploadData);
  };

  return (
    <div className="App">
      <div className="container">
        <h1>📝 Simple Message App</h1>
        
        {/* Tab Navigation */}
        <div className="tab-navigation">
          <button
            className={`tab-button ${activeTab === 'messages' ? 'active' : ''}`}
            onClick={() => setActiveTab('messages')}
          >
            💬 Messages ({messages.length})
          </button>
          <button
            className={`tab-button ${activeTab === 'upload' ? 'active' : ''}`}
            onClick={() => setActiveTab('upload')}
          >
            📤 Upload File
          </button>
        </div>

        {/* Tab Content */}
        {activeTab === 'upload' ? (
          <FileUpload
            onUploadSuccess={handleUploadSuccess}
            previewRows={20}
            />
        ) : (
          <>
            {/* Message Form */}
            <form onSubmit={handleSubmit} className="input-form">
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder="Enter your message"
                disabled={loading}
              />
              <button type="submit" disabled={loading}>
                {loading ? 'Adding...' : 'Add Message'}
              </button>
            </form>
            
            {/* Error Message */}
            {error && <div className="error">{error}</div>}
            
            {/* Messages List */}
            <div className="messages-container">
              {messages.length === 0 ? (
                <p>No messages yet</p>
              ) : (
                messages.map((msg) => (
                  <div key={msg.id} className="message-item">
                    <div className="message-content">{msg.text}</div>
                    <button
                      className="delete-btn"
                      onClick={() => handleDelete(msg.id)}
                      disabled={loading}
                    >
                      🗑️
                    </button>
                  </div>
                ))
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default App;