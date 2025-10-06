import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import axios from 'axios';
import App from './App';

// axios is automatically mocked from __mocks__/axios.js

describe('App Component', () => {
  beforeEach(() => {
    // Clear mock data before each test
    jest.clearAllMocks();
  });

  test('renders main heading', async () => {
    // Setup mock response
    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: [] }
    });

    render(<App />);
    
    const heading = screen.getByText(/Simple Message App/i);
    expect(heading).toBeInTheDocument();
    
    // Verify API was called
    await waitFor(() => {
      expect(axios.get).toHaveBeenCalledWith('http://localhost:5000/api/messages');
    });
  });

  test('shows empty state when no messages', async () => {
    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: [] }
    });

    render(<App />);
    
    const emptyState = await screen.findByText(/No messages yet/i);
    expect(emptyState).toBeInTheDocument();
  });

  test('displays messages from API', async () => {
    const mockMessages = [
      { id: 1, text: 'Test message 1', created_at: '2024-01-01T12:00:00' },
      { id: 2, text: 'Test message 2', created_at: '2024-01-01T13:00:00' }
    ];

    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: mockMessages }
    });

    render(<App />);
    
    const message1 = await screen.findByText('Test message 1');
    const message2 = await screen.findByText('Test message 2');
    
    expect(message1).toBeInTheDocument();
    expect(message2).toBeInTheDocument();
  });

  test('adds new message when form is submitted', async () => {
    // Mock initial load
    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: [] }
    });

    render(<App />);
    
    // Wait for initial load to complete
    await screen.findByText(/No messages yet/i);
    
    const input = screen.getByPlaceholderText(/Enter your message/i);
    const button = screen.getByRole('button', { name: /Add Message/i });
    
    // Type message
    fireEvent.change(input, { target: { value: 'New test message' } });
    
    // Mock POST response
    axios.post.mockResolvedValueOnce({
      data: { success: true, id: 1 }
    });
    
    // Mock GET response after adding (refresh)
    axios.get.mockResolvedValueOnce({
      data: { 
        success: true, 
        messages: [{ 
          id: 1, 
          text: 'New test message', 
          created_at: new Date().toISOString() 
        }]
      }
    });
    
    // Submit form
    await act(async () => {
      fireEvent.click(button);
    });
    
    // Verify API calls
    await waitFor(() => {
      expect(axios.post).toHaveBeenCalledWith(
        'http://localhost:5000/api/messages',
        { text: 'New test message' }
      );
      expect(input.value).toBe(''); // Input should be cleared
    });
  });

  test('shows error when adding empty message', async () => {
    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: [] }
    });

    render(<App />);
    
    // Wait for initial load to complete first
    await screen.findByText(/No messages yet/i);
    
    // NOW the button should be in its normal state
    const button = screen.getByRole('button', { name: /Add Message/i });
    
    // Submit empty form
    fireEvent.click(button);
    
    // Check for error message
    const error = await screen.findByText(/Please enter some text/i);
    expect(error).toBeInTheDocument();
    
    // Verify no API call was made
    expect(axios.post).not.toHaveBeenCalled();
  });

  test('deletes message when delete button clicked', async () => {
    const mockMessages = [
      { id: 1, text: 'Message to delete', created_at: '2024-01-01T12:00:00' }
    ];

    // Initial load with one message
    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: mockMessages }
    });

    render(<App />);
    
    // Wait for message to appear
    await screen.findByText('Message to delete');
    
    // Find and click delete button
    const deleteButton = screen.getByText('🗑️');
    
    // Mock DELETE response
    axios.delete.mockResolvedValueOnce({
      data: { success: true }
    });
    
    // Mock GET response after deletion (empty list)
    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: [] }
    });
    
    // Click delete
    await act(async () => {
      fireEvent.click(deleteButton);
    });
    
    // Verify delete was called
    await waitFor(() => {
      expect(axios.delete).toHaveBeenCalledWith(
        'http://localhost:5000/api/messages/1'
      );
    });
  });

  test('handles API errors gracefully', async () => {
    // Mock a network error
    axios.get.mockRejectedValueOnce(new Error('Network Error'));

    render(<App />);
    
    // Should show error message
    const error = await screen.findByText(/Failed to load messages/i);
    expect(error).toBeInTheDocument();
  });

  test('disables form during submission', async () => {
    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: [] }
    });

    render(<App />);
    
    await screen.findByText(/No messages yet/i);
    
    const input = screen.getByPlaceholderText(/Enter your message/i);
    const button = screen.getByRole('button', { name: /Add Message/i });
    
    // Type message
    fireEvent.change(input, { target: { value: 'Test' } });
    
    // Mock a slow response
    axios.post.mockImplementation(() => 
      new Promise(resolve => setTimeout(() => 
        resolve({ data: { success: true, id: 1 } }), 100
      ))
    );
    
    // Mock the refresh after adding
    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: [] }
    });
    
    // Submit form
    fireEvent.click(button);
    
    // Button should show loading state
    expect(button).toHaveTextContent('Adding...');
    expect(input).toBeDisabled();
    
    // Wait for submission to complete
    await waitFor(() => {
      expect(button).toHaveTextContent('Add Message');
    });
  });

  test('message count updates correctly', async () => {
    const mockMessages = [
      { id: 1, text: 'Message 1', created_at: '2024-01-01T12:00:00' },
      { id: 2, text: 'Message 2', created_at: '2024-01-01T13:00:00' },
      { id: 3, text: 'Message 3', created_at: '2024-01-01T14:00:00' }
    ];

    axios.get.mockResolvedValueOnce({
      data: { success: true, messages: mockMessages }
    });

    render(<App />);
    
    const messageCount = await screen.findByText(/Messages \(3\)/i);
    expect(messageCount).toBeInTheDocument();
  });
});