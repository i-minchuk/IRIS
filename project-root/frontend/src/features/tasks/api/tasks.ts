import client from '@/shared/api/client';
import type { Task, TaskCreateInput, TaskUpdateInput } from '../types';

export const getTasks = async (params?: { assignee_id?: number; creator_id?: number; page_size?: number }): Promise<Task[]> => {
  const { data } = await client.get('/tasks', { params: { page_size: 100, ...params } });
  return data.items ?? [];
};

export const getTodayTasks = async (): Promise<Task[]> => {
  const { data } = await client.get('/tasks/today');
  return data;
};

export const getProjectTasks = async (projectId: number): Promise<Task[]> => {
  const { data } = await client.get(`/tasks/project/${projectId}`);
  return data;
};

export const getTask = async (id: number): Promise<Task> => {
  const { data } = await client.get(`/tasks/${id}`);
  return data;
};

export const createTask = async (payload: TaskCreateInput): Promise<Task> => {
  const { data } = await client.post('/tasks', payload);
  return data;
};

export const updateTask = async (id: number, payload: TaskUpdateInput): Promise<Task> => {
  const { data } = await client.patch(`/tasks/${id}`, payload);
  return data;
};

export const updateTaskStatus = async (id: number, status: string, percent_complete?: number) => {
  const { data } = await client.patch(`/tasks/${id}/status`, { status, percent_complete });
  return data;
};

export const deleteTask = async (id: number) => {
  const { data } = await client.delete(`/tasks/${id}`);
  return data;
};

export const startTask = async (id: number) => {
  const { data } = await client.post(`/tasks/${id}/start`);
  return data;
};

export const stopTask = async (id: number) => {
  const { data } = await client.post(`/tasks/${id}/stop`);
  return data;
};

export const logTime = async (id: number, minutes: number) => {
  const { data } = await client.put(`/tasks/${id}/log-time`, { minutes });
  return data;
};
