import test from 'node:test';
import assert from 'node:assert/strict';
import {visiblePage} from '../app/navigation.mjs';

test('operational roles retain navigation to their everyday workflows', () => {
  for (const role of ['buyer', 'approver', 'stores', 'quality', 'requester', 'viewer', 'sales', 'production']) {
    for (const page of ['overview', 'orders', 'receipts', 'items', 'requisitions']) {
      assert.equal(visiblePage(page, role), true, `${role}: ${page}`);
    }
  }
});
test('sensitive pages retain their explicit role restrictions', () => {
  for (const role of ['buyer', 'approver', 'stores', 'viewer']) {
    for (const page of ['books', 'settings', 'automation', 'payments', 'bankStatements', 'assets']) assert.equal(visiblePage(page, role), false);
  }
  assert.equal(visiblePage('books', 'finance'), true);
  assert.equal(visiblePage('settings', 'finance'), true);
  assert.equal(visiblePage('automation', 'finance'), false);
  assert.equal(visiblePage('automation', 'admin'), true);
  assert.equal(visiblePage('orders', 'supplier'), false);
});
test('disabled optional modules do not appear in navigation', () => {
  assert.equal(visiblePage('productionOrders', 'admin', {manufacturing: false}), false);
  assert.equal(visiblePage('boms', 'admin', {manufacturing: true}), true);
  assert.equal(visiblePage('salesOrders', 'admin', {sales: false}), false);
  assert.equal(visiblePage('orders', 'admin', {manufacturing: false, sales: false}), true);
});
