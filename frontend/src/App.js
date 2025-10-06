import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './App.css';

const API_URL = 'http://localhost:5000/api';

function App() {
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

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

  return (
    <div className="App">
      <div className="container">
        <h1>📝 Simple Message App</h1>
        
        {/* Input Form */}
        <form onSubmit={handleSubmit} className="input-form">
          <input
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            placeholder="Enter your message..."
            disabled={loading}
            className="text-input"
          />
          <button 
            type="submit" 
            disabled={loading}
            className="submit-button"
          >
            {loading ? 'Adding...' : 'Add Message'}
          </button>
        </form>

        {/* Error Display */}
        {error && <div className="error">{error}</div>}

        {/* Messages List */}
        <div className="messages-container">
          <h2>Messages ({messages.length})</h2>
          
          {loading && messages.length === 0 ? (
            <p>Loading...</p>
          ) : messages.length === 0 ? (
            <p className="empty-state">No messages yet. Add one above!</p>
          ) : (
            <ul className="messages-list">
              {messages.map((message) => (
                <li key={message.id} className="message-item">
                  <div className="message-content">
                    <p>{message.text}</p>
                    <small>{new Date(message.created_at).toLocaleString()}</small>
                  </div>
                  <button 
                    onClick={() => handleDelete(message.id)}
                    className="delete-button"
                  >
                    🗑️
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

export default App;