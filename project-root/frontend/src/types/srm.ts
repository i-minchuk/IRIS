// SRM / Procurement types

export type SupplierStatus = 'draft' | 'verification' | 'approved' | 'active' | 'suspended' | 'blacklisted' | 'archived';
export type SupplierType = 'manufacturer' | 'distributor' | 'contractor' | 'service_provider' | 'customer';
export type SupplierCategory = 'materials' | 'equipment' | 'services' | 'subcontractors' | 'supply';

export interface Supplier {
  id: number;
  name: string;
  inn: string;
  kpp?: string;
  ogrn?: string;
  type: SupplierType;
  category: SupplierCategory;
  status: SupplierStatus;
  rating: number;
  contact_name: string;
  contact_email: string;
  contact_phone: string;
  address: string;
  website?: string;
  verified_by_legal: boolean;
  verified_by_accountant: boolean;
  created_at: string;
  updated_at: string;
}

/** Заказчик — отдельное хранилище (srm_customers), поля совпадают с поставщиком. */
export type Customer = Supplier;

export type PurchaseRequestStatus = 'draft' | 'submitted' | 'manager_review' | 'director_review' | 'approved' | 'rejected' | 'rfq_sent' | 'quotation_received' | 'comparison' | 'po_issued' | 'completed';

export interface PurchaseRequest {
  id: number;
  number?: string;
  title: string;
  description: string;
  project_id: number;
  project_name: string;
  status: PurchaseRequestStatus;
  requester: string;
  amount: number;
  currency: string;
  priority: 'low' | 'medium' | 'high' | 'critical';
  created_at: string;
  deadline: string;
}

export type ContractStatus = 'draft' | 'legal_review' | 'negotiation' | 'approved' | 'signed' | 'active' | 'completed' | 'terminated';

export interface Contract {
  id: number;
  number: string;
  title: string;
  supplier_id: number;
  supplier_name: string;
  status: ContractStatus;
  amount: number;
  margin_pct?: number;
  currency: string;
  start_date: string;
  end_date: string;
  project_id: number;
  project_name: string;
  attachment_name?: string;
  attachment_stored?: string;
}

export type OrderStatus = 'draft' | 'submitted' | 'confirmed' | 'in_production' | 'shipped' | 'in_transit' | 'customs' | 'delivered' | 'inspection' | 'accepted' | 'rejected' | 'completed';

export interface PurchaseOrder {
  id: number;
  number: string;
  contract_id: number;
  supplier_name: string;
  status: OrderStatus;
  amount: number;
  currency: string;
  order_date: string;
  delivery_date: string;
  project_id: number;
  project_name: string;
}

export type InvoiceStatus =
  | 'draft'
  | 'on_approval'
  | 'to_pay'
  | 'paid'
  // legacy-статусы (старые данные)
  | 'received'
  | 'verified'
  | 'approved'
  | 'overdue'
  | 'cancelled';

export interface InvoiceItem {
  id?: number;
  invoice_id?: number;
  position: number;
  name: string;
  article?: string | null;
  quantity: number;
  unit: string;
  price?: number | null;
}

export interface Invoice {
  id: number;
  number: string;
  supplier_name: string;
  contract_id: number;
  order_id?: number;
  status: InvoiceStatus;
  amount: number;
  currency: string;
  issue_date: string;
  due_date: string;
  paid_date?: string;
  project_id?: number | null;
  project_name?: string | null;
  items?: InvoiceItem[];
}

/** Выигранный тендер как вариант проекта для счёта. */
export interface WonProject {
  id: number;
  name: string;
}

/** Позиция прихода по оплаченному счёту. */
export interface StockArrival {
  id: number;
  invoice_id: number;
  invoice_number: string;
  position: number;
  item_name: string;
  article?: string | null;
  quantity: number;
  unit: string;
  project_id?: number | null;
  project_name?: string | null;
  status: 'expected' | 'received';
  received_at?: string | null;
  created_at: string;
}


// ---------- Issue requests (выдача оборудования) ----------

export type IssueRequestStatus =
  | 'submitted'
  | 'picking'
  | 'issued'
  | 'accepted'
  | 'packed'
  | 'shipped'
  | 'written_off'
  | 'cancelled';

export interface IssueItem {
  id: number;
  request_id: number;
  name: string;
  quantity: number;
  unit: string;
}

export interface IssueRequest {
  id: number;
  number: string;
  project_id?: number | null;
  project_name?: string | null;
  assignee_id?: number | null;
  assignee_name?: string | null;
  status: IssueRequestStatus;
  comment?: string | null;
  created_by: number;
  created_by_name: string;
  issued_at?: string | null;
  accepted_at?: string | null;
  shipped_at?: string | null;
  written_off_at?: string | null;
  created_at: string;
  items: IssueItem[];
}

export type IssueRequestCreatePayload = {
  project_id?: number | null;
  assignee_id?: number | null;
  comment?: string;
  items: { name: string; quantity: number; unit: string }[];
};

export type IssueRequestUpdatePayload = Partial<IssueRequestCreatePayload>;


// ---------- Warehouse (склад) ----------

export type StockMoveReason = 'create' | 'receipt' | 'issue' | 'adjust' | 'return';

export interface WarehouseItem {
  id: number;
  name: string;
  article?: string | null;
  unit: string;
  quantity: number;
  project_id?: number | null;
  project_name?: string | null;
}

export interface StockMove {
  id: number;
  item_id: number;
  change: number;
  balance_after: number;
  reason: StockMoveReason;
  request_id?: number | null;
  request_number?: string | null;
  comment?: string | null;
  created_by: string;
  created_at: string;
}

export interface StockAvailability {
  name: string;
  unit?: string | null;
  quantity: number;
  matches: number;
}

export type WarehouseItemCreatePayload = {
  name: string;
  article?: string;
  unit: string;
  quantity: number;
};

export type WarehouseItemUpdatePayload = Partial<Pick<WarehouseItem, 'name' | 'article' | 'unit'>>;


// ---------- Returns (возврат оборудования на склад) ----------

export type ReturnStatus = 'submitted' | 'accepted' | 'cancelled';
export type ReturnKind = 'defect' | 'excess';

export interface ReturnItem {
  id: number;
  return_id: number;
  name: string;
  quantity: number;
  unit: string;
}

export interface ReturnRequest {
  id: number;
  number: string;
  installer_id: number;
  installer_name: string;
  status: ReturnStatus;
  kind: ReturnKind;
  reason?: string | null;
  project_id?: number | null;
  project_name?: string | null;
  accepted_at?: string | null;
  accepted_by_name?: string | null;
  created_at: string;
  items: ReturnItem[];
}

export type ReturnRequestCreatePayload = {
  items: { name: string; quantity: number; unit: string }[];
  kind: ReturnKind;
  reason?: string;
  project_id?: number;
  project_name?: string;
};

/** Оборудование монтажника, принятое в работу (агрегат по заявкам). */
export interface MyEquipmentItem {
  name: string;
  unit: string;
  quantity: number;
  requests: string[];
  project_name?: string | null;
}

// ---------- История возвратов по заявке (выдано -> возвращено) ----------

/** Итог по позиции заявки: сколько выдано и сколько возвращено по проекту. */
export interface IssueReturnSummary {
  name: string;
  unit?: string | null;
  issued: number;
  returned_accepted: number;
  returned_pending: number;
}

/** История возвратов по проекту заявки: итоги по позициям + список возвратов. */
export interface IssueRequestReturns {
  totals: IssueReturnSummary[];
  returns: ReturnRequest[];
}
