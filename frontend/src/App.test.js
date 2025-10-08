import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App';
import axios from 'axios';

// Mock axios at the module level
jest.mock('axios');

describe('App Component', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    // IMPORTANT: Set default mock BEFORE any test
    axios.get.mockResolvedValue({ data: { messages: [] } });
    axios.post.mockResolvedValue({ data: { id: 1, text: 'New message' } });
    axios.delete.mockResolvedValue({});
  });

  test('renders main heading', () => {
    render(<App />);
    expect(screen.getByText(/Simple Message App/i)).toBeInTheDocument();
  });

  test('shows empty state when no messages', async () => {
    render(<App />);
    
    const emptyState = await screen.findByText(/No messages yet/i);
    expect(emptyState).toBeInTheDocument();
  });

  test('displays messages from API', async () => {
    axios.get.mockResolvedValue({ 
      data: { 
        messages: [
          { id: 1, text: 'Test message 1' },
          { id: 2, text: 'Test message 2' }
        ] 
      } 
    });
    
    render(<App />);
    
    const message1 = await screen.findByText('Test message 1');
    const message2 = await screen.findByText('Test message 2');
    
    expect(message1).toBeInTheDocument();
    expect(message2).toBeInTheDocument();
  });

  test('adds new message when form is submitted', async () => {
    render(<App />);
    
    // Wait for initial load - button should NOT be disabled
    await waitFor(() => {
      const button = screen.getByRole('button', { name: /Add Message/i });
      expect(button).not.toBeDisabled();
    });
    
    const input = screen.getByPlaceholderText(/Enter your message/i);
    const button = screen.getByRole('button', { name: /Add Message/i });
    
    // Type and submit
    await userEvent.type(input, 'New message');
    fireEvent.click(button);
    
    // Wait for axios.post to be called
    await waitFor(() => {
      expect(axios.post).toHaveBeenCalledWith(
        'http://localhost:5000/api/messages',
        { text: 'New message' }
      );
    });
  });

  test('shows error when adding empty message', async () => {
    render(<App />);
    
    // Wait for button to be enabled
    await waitFor(() => {
      const button = screen.getByRole('button', { name: /Add Message/i });
      expect(button).not.toBeDisabled();
    });
    
    const button = screen.getByRole('button', { name: /Add Message/i });
    
    // Click without typing anything
    fireEvent.click(button);
    
    // Error should appear immediately
    const error = screen.getByText(/Please enter some text/i);
    expect(error).toBeInTheDocument();
  });

  test('deletes message when delete button clicked', async () => {
    axios.get.mockResolvedValue({ 
      data: { 
        messages: [{ id: 1, text: 'Message to delete' }] 
      } 
    });
    
    render(<App />);
    
    await screen.findByText('Message to delete');
    
    const deleteButton = screen.getByText('🗑️');
    fireEvent.click(deleteButton);
    
    await waitFor(() => {
      expect(axios.delete).toHaveBeenCalledWith(
        'http://localhost:5000/api/messages/1'
      );
    });
  });

  test('handles API errors gracefully', async () => {
    axios.get.mockRejectedValue(new Error('Network Error'));
    
    render(<App />);
    
    const errorMessage = await screen.findByText(/Failed to load messages/i);
    expect(errorMessage).toBeInTheDocument();
  });

  test('disables form during submission', async () => {
    // Mock a slow POST request
    axios.post.mockImplementation(() => 
      new Promise(resolve => setTimeout(() => resolve({ data: { id: 1 } }), 500))
    );
    
    render(<App />);
    
    // Wait for button to be enabled first
    await waitFor(() => {
      const button = screen.getByRole('button', { name: /Add Message/i });
      expect(button).not.toBeDisabled();
    });
    
    const input = screen.getByPlaceholderText(/Enter your message/i);
    const button = screen.getByRole('button', { name: /Add Message/i });
    
    await userEvent.type(input, 'Test message');
    fireEvent.click(button);
    
    // Button should be disabled during submission
    await waitFor(() => {
      expect(button).toBeDisabled();
      expect(input).toBeDisabled();
    });
  });

  test('message count updates correctly', async () => {
    axios.get.mockResolvedValue({ 
      data: { 
        messages: [
          { id: 1, text: 'Message 1' },
          { id: 2, text: 'Message 2' },
          { id: 3, text: 'Message 3' }
        ] 
      } 
    });
    
    render(<App />);
    
    const messageCount = await screen.findByText(/Messages \(3\)/i);
    expect(messageCount).toBeInTheDocument();
  });
});