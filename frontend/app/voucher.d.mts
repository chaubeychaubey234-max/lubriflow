export function digits(currency?:string):number;
export function voucher(record:Record<string,any>):{subtotal:number;tax:number;freight:number;total:number;netLines:number[]};
export function commitments(orders:Record<string,any>[],base:string):string;
