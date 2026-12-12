/** Browser-safe bank contracts. No master-bank credentials belong here. */
export interface User {
  id: string;
  username: string;
  display_name: string;
  role: 'client' | 'advisor' | 'admin';
}
export interface SessionInfo {
  user: User | null;
  csrf_token: string;
  chat_available: boolean;
}
export interface Account {
  account_id: string;
  iban: string;
  balance_minor: number;
  currency: string;
  status: string;
}
export interface Profile {
  user_id: string;
  display_name: string;
  address: string;
  phone: string;
  category: 'standard' | 'premium';
  version: number;
}
export interface AccountView { account: Account; profile: Profile; client: User }
export interface Draft {
  confirmation_id: string;
  to_iban: string;
  amount_minor: number;
  expires_at?: number;
}
export interface TransferReceipt {
  confirmation_id: string;
  booked?: boolean;
}
export interface ChatResponse {
  message: string;
  confirmation?: Draft;
  refresh?: boolean;
}
