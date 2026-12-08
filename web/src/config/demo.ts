// Seeded identities of db/seed/010_managers_customers.sql (fictional). Keep in sync with the seed.
export const MANAGER_ID_PATTERN = /^[A-Za-z0-9_-]{1,64}$/;

export interface DemoManager {
  id: string;
  name: string;
}
export interface DemoCustomer {
  id: string;
  name: string;
}

export const MANAGERS: DemoManager[] = [
  { id: "mgr-001", name: "Gerente Exemplo Um" },
  { id: "mgr-002", name: "Gerente Exemplo Dois" },
];

export const CUSTOMERS: DemoCustomer[] = [
  { id: "cus-001", name: "Ana Exemplo Souza" },
  { id: "cus-002", name: "Bruno Teste Lima" },
  { id: "cus-003", name: "Carla Modelo Alves" },
  { id: "cus-004", name: "Diego Amostra Reis" },
  { id: "cus-005", name: "Elisa Ficticia Prado" },
];

export const DEFAULT_MANAGER = "mgr-001";
export const DEFAULT_CUSTOMER = "cus-001";
