import apiClient from '@/shared/api/client';

export interface ChatContact {
  id: number;
  full_name: string;
  role: string;
  unread_count: number;
  last_message?: string | null;
  last_message_at?: string | null;
}

export interface ChatMessage {
  id: number;
  sender_id: number;
  sender_name: string;
  recipient_id: number;
  recipient_name: string;
  text: string;
  is_read: boolean;
  created_at: string;
}

export async function getChatContacts(): Promise<ChatContact[]> {
  const { data } = await apiClient.get<ChatContact[]>('/chat/contacts');
  return data;
}

export async function getChatMessages(withUserId: number): Promise<ChatMessage[]> {
  const { data } = await apiClient.get<ChatMessage[]>('/chat/messages', {
    params: { with_user_id: withUserId },
  });
  return data;
}

export async function sendChatMessage(
  recipientId: number,
  text: string,
): Promise<ChatMessage> {
  const { data } = await apiClient.post<ChatMessage>('/chat/messages', {
    recipient_id: recipientId,
    text,
  });
  return data;
}

export async function getChatUnread(): Promise<{ sender_id: number; unread_count: number }[]> {
  const { data } = await apiClient.get('/chat/unread');
  return data;
}
