import test from "node:test";
import assert from "node:assert/strict";
import {voucher,commitments} from "../app/voucher.mjs";
test("half-up discount and header VAT are applied per line",()=>{
  assert.deepEqual(voucher({tax:5,freight:"1.50",lines:[{qty:1,price:"1.005",discount:50},{qty:2,price:100,taxRate:0}]}),
    {subtotal:200.5,tax:0.03,freight:1.5,total:202.03,netLines:[0.5,200]});
});
test("zero and three decimals and small quantities",()=>{
  assert.equal(voucher({currency:"JPY",lines:[{qty:1,price:5,discount:50}]}).total,2);
  assert.equal(voucher({currency:"KWD",lines:[{qty:1,price:"1.235",taxRate:5}]}).total,1.297);
  assert.equal(voucher({lines:[{qty:1e-6,price:5000}]}).total,0.01);
});
test("dashboard separates currencies and excludes closed orders",()=>{
  const lines=[{qty:1,price:5}];
  assert.equal(commitments([{lines},{lines,currency:"USD"},{lines,status:"Closed"}],"AED"),"AED 5 · USD 5");
});
