export type TaskType =
  | 'production'
  | 'document'
  | 'approval'
  | 'review'
  | 'issue'
  | 'planning'
  | 'meeting'
  | 'other';

export type TaskStatus =
  | 'new'
  | 'in_progress'
  | 'on_hold'
  | 'done'
  | 'cancelled'
  | 'review'
  | 'approval';

export type TaskPriority = 'low' | 'normal' | 'high' | 'critical';

export interface Task {
  id: number;
  title: string;
  description?: string | null;
  type: TaskType;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  started_at: string | null;
  completed_at: string | null;
  assignee_id: number | null;
  assignee_name?: string | null;
  creator_id: number;
  creator_name?: string | null;
  project_id: number | null;
  project_code?: string | null;
  project_name?: string | null;
  route_id: number | null;
  operation_id: number | null;
  operation_code?: string | null;
  operation_name?: string | null;
  document_id: number | null;
  document_number?: string | null;
  work_center_id: number | null;
  work_center_name?: string | null;
  estimated_hours: number | null;
  actual_hours: number | null;
  percent_complete: number;
  overdue_days: number | null;
  metadata?: Record<string, any> | null;
  created_at: string;
  updated_at: string | null;
}

export interface TaskCreateInput {
  title: string;
  description?: string | null;
  type?: TaskType;
  priority?: TaskPriority;
  due_date?: string | null;
  assignee_id?: number | null;
  project_id?: number | null;
  route_id?: number | null;
  operation_id?: number | null;
  document_id?: number | null;
  work_center_id?: number | null;
  estimated_hours?: number | null;
  metadata?: Record<string, any> | null;
}

export interface TaskUpdateInput {
  title?: string;
  description?: string | null;
  type?: TaskType;
  status?: TaskStatus;
  priority?: TaskPriority;
  due_date?: string | null;
  assignee_id?: number | null;
  project_id?: number | null;
  route_id?: number | null;
  operation_id?: number | null;
  document_id?: number | null;
  work_center_id?: number | null;
  estimated_hours?: number | null;
  actual_hours?: number | null;
  percent_complete?: number;
  metadata?: Record<string, any> | null;
}
