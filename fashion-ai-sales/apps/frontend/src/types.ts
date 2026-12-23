export type CheckoutState = 'browse' | 'cart' | 'review' | 'confirm' | 'paid';

export type ActionType =
  | 'add_to_cart'
  | 'update_cart_item'
  | 'remove_cart_item'
  | 'view_size_chart'
  | 'apply_promo'
  | 'proceed_to_checkout'
  | 'confirm_payment'
  | 'lookup_order';

export interface Citation {
  source: string;
  section: string;
  snippet?: string | null;
}

export interface SkuInfo {
  sku_id: string;
  size: string;
  color: string;
  stock: number;
}

export interface ProductCard {
  product_id: string;
  name: string;
  category: string;
  gender: string;
  fit: string;
  fabric: string;
  features: string[];
  price_vnd: number;
  recommended_size?: string | null;
  available_colors: string[];
  skus: SkuInfo[];
  reason?: string | null;
}

export interface CartItemView {
  sku_id: string;
  product_id: string;
  product_name: string;
  size: string;
  color: string;
  unit_price_vnd: number;
  qty: number;
  line_total_vnd: number;
  stock: number;
}

export interface CartSummary {
  items: CartItemView[];
  subtotal_vnd: number;
  promo_code?: string | null;
  discount_vnd: number;
  shipping_fee_vnd: number;
  total_vnd: number;
  confirm_token?: string | null;
}

export interface OrderItemView {
  sku_id: string;
  product_id: string;
  product_name: string;
  size: string;
  color: string;
  unit_price_vnd: number;
  qty: number;
  line_total_vnd: number;
}

export interface OrderView {
  order_id: string;
  session_id: string;
  status: string;
  subtotal_vnd: number;
  discount_vnd: number;
  shipping_fee_vnd: number;
  total_vnd: number;
  promo_code?: string | null;
  customer_name?: string | null;
  customer_phone?: string | null;
  shipping_address?: string | null;
  created_at: string;
  items: OrderItemView[];
}

export interface UIAction {
  id: string;
  type: ActionType;
  label: string;
  payload: Record<string, unknown>;
}

export interface ChatResponse {
  session_id: string;
  trace_id: string;
  reply: string;
  state: CheckoutState;
  citations: Citation[];
  product_cards: ProductCard[];
  cart_summary?: CartSummary | null;
  ui_actions: UIAction[];
  order?: OrderView | null;
  error?: { code: string; message: string } | null;
}

export interface TraceStepEvent {
  step: string;
  elapsed_ms?: number;
  latency_ms?: number;
  trace_id?: string;
  worker?: string;
  model?: string;
  mode?: string;
  workers?: string[];
  skills?: string[];
  tool?: string;
  tool_calls?: string[];
  tokens?: number;
  stop_reason?: string;
  is_error?: boolean;
  abstain?: boolean;
  hits?: number;
  top_score?: number;
  sources?: string[];
  code?: string;
  reason?: string;
  message?: string;
  label?: string;
  [key: string]: unknown;
}

export interface TraceDetail {
  trace_id: string;
  session_id: string;
  endpoint: string;
  events: TraceStepEvent[];
  prompt_tokens: number;
  completion_tokens: number;
  latency_ms: number;
  error_code?: string | null;
  created_at: string;
}

export interface MessageEntry {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  response?: ChatResponse;
}
