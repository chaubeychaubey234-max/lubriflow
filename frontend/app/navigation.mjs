// Navigation is discoverability only. API authorization remains authoritative.
export function visiblePage(key, role, modules = {}) {
  if (role === 'supplier') return false;
  if (key === 'customerPayments' && !['admin', 'finance', 'sales'].includes(role)) return false;
  if (['boms', 'productionOrders'].includes(key) && modules.manufacturing === false) return false;
  if (['salesQuotes', 'salesReturns', 'customerCredits', 'salesOrders', 'deliveries', 'salesInvoices', 'customerPayments', 'receiptsAR'].includes(key) && modules.sales === false) return false;
  if (key === 'procurementInsights') return ['admin', 'buyer', 'approver', 'finance'].includes(role);
  if (['books', 'settings', 'payments', 'bankStatements', 'assets'].includes(key)) return ['admin', 'finance'].includes(role);
  if (key === 'automation') return role === 'admin';
  return true;
}
