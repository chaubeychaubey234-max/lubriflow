// Use integer minor units and the same half-up rounding order as the API.
export function digits(currency) {
  const code = String(currency || "AED").toUpperCase();
  if ("BHD IQD JOD KWD LYD OMR TND".split(" ").includes(code)) return 3;
  if ("BIF CLP DJF GNF JPY KMF KRW PYG RWF UGX VND VUV XAF XOF XPF".split(" ").includes(code)) return 0;
  return 2;
}
function decimal(input) {
  const m = /^([+-]?)(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i.exec(String(input || 0));
  if (!m || Math.abs(Number(m[4]||0))>320) return [0n,1n];
  const power=(m[3]||"").length-Number(m[4]||0);
  const value=BigInt(m[2]+(m[3]||""))*(m[1]==="-"?-1n:1n);
  return [value*10n**BigInt(Math.max(0,-power)),10n**BigInt(Math.max(0,power))];
}
function round(n,d) {
  return n<0n ? -round(-n,d) : (n+d/2n)/d;
}
export function voucher(r) {
  const scale=10n**BigInt(digits(r.currency));
  const amount=n=>Number(n)/Number(scale);
  let subtotal=0n, tax=0n;
  const netLines=(r.lines||[]).map(line=>{
    const [qty,q]=decimal(line.qty),[price,p]=decimal(line.price);
    const [discount,d]=decimal(line.discount),[rate,t]=decimal(line.taxRate??r.tax);
    const gross=round(qty*price*scale,q*p);
    const net=gross-round(gross*discount,100n*d);
    subtotal+=net;
    tax+=round(net*rate,100n*t);
    return amount(net);
  });
  const [f,denominator]=decimal(r.freight);
  const freight=round(f*scale,denominator);
  return {subtotal:amount(subtotal), tax:amount(tax),freight:amount(freight),
    total:amount(subtotal+tax+freight),netLines};
}
export function commitments(orders,base) {
  const byCurrency=new Map();
  for(const order of orders) {
    if(["Closed","Cancelled"].includes(order.status))continue;
    const code=order.currency||base;
    const scale=10**digits(code);
    byCurrency.set(code,(byCurrency.get(code)||0)+Math.round(voucher({...order,currency:code}).total*scale));
  }
  if(!byCurrency.size)byCurrency.set(base,0);
  return Array.from(byCurrency,([code,v])=>code+" "+new Intl.NumberFormat("en",{maximumFractionDigits:digits(code)}).format(v/10**digits(code))).join(" · ");
}
