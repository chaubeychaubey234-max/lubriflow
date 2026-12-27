# Field editing permissions

Administrators are included in every row. Ownership, company permissions, document state, date locks and downstream activity still apply. Workflow eligibility requires the underlying grant and an enabled workflow. The table lists the shared editor only. Specialist screens have additional operations.

| Collection | Grant | Field label | Additional roles | Visibility | State | Mode |
|---|---|---|---|---|---|---|
| assets | assetLocation | asset location | finance | notes | Active | Manual or confirmed |
| bankStatements | bankMemo | bank review memo | finance | notes | Unreconciled | Manual or confirmed |
| branches | branchAddress | branch address | — | logistics | Check record | Manual only |
| contracts | contractMemo | contract memo | — | notes | Check record | Manual or confirmed |
| customers | customerPhone | customer phone | sales | contactDetails | Check record | Manual or confirmed |
| financeBudgets | budgetMemo | budget memo | finance | notes | Check record | Manual or confirmed |
| financeSchedules | scheduleMemo | schedule memo | finance | notes | Active | Manual or confirmed |
| invoices | billNote | bill note | finance | notes | Pending match or Exception | Manual or confirmed |
| items | itemCategory | item category | buyer | catalogue | Check record | Manual or confirmed |
| items | itemSpecification | item specification | buyer | catalogue | Check record | Manual or confirmed |
| items | itemLeadTime | item lead days | buyer | planning | Check record | Manual or confirmed |
| items | itemReorder | reorder point | buyer | planning | Check record | Manual or confirmed |
| items | itemTarget | target stock | buyer | planning | Check record | Manual or confirmed |
| items | itemPack | pack size | buyer | planning | Check record | Manual or confirmed |
| items | itemMinimum | minimum order | buyer | planning | Check record | Manual or confirmed |
| orders | draftOrderQuantity | order quantity | buyer | lines + amounts | Draft | Manual or confirmed |
| orders | draftOrderPrice | order price | buyer | lines + amounts | Draft | Manual or confirmed |
| orders | draftReference | order reference | buyer | references | Draft | Manual or confirmed |
| orders | draftNote | order note | buyer | notes | Draft | Manual or confirmed |
| orders | draftDestination | destination | buyer | logistics | Draft | Manual or confirmed |
| orders | draftTerms | delivery terms | buyer | logistics | Draft | Manual or confirmed |
| orders | draftDispatch | dispatch method | buyer | logistics | Draft | Manual or confirmed |
| paymentProposals | proposalSchedule | payment schedule | finance | dates | Pending review · author only | Manual or confirmed |
| paymentProposals | proposalNote | payment proposal note | finance | notes | Pending review · author only | Manual or confirmed |
| productionOrders | productionNote | production note | production | notes | Draft | Manual or confirmed |
| productionOrders | productionSize | production quantity | production | stock | Draft | Manual or confirmed |
| projects | projectMemo | project memo | finance | notes | Check record | Manual or confirmed |
| receipts | inspectionNote | inspection note | quality stores | notes | Inspection hold or Quality hold | Manual or confirmed |
| requisitions | requestNote | request note | requester buyer | notes | Pending · author only | Manual or confirmed |
| reservations | reservationNote | reservation note | stores | notes | Active | Manual or confirmed |
| rfqs | rfqDeadline | rfq deadline | buyer | dates | Open | Manual or confirmed |
| rfqs | rfqNote | rfq note | buyer | notes | Open | Manual or confirmed |
| salesOrders | salesOrderQuantity | sales order quantity | sales | lines + amounts | Open | Manual or confirmed |
| salesOrders | salesDue | sales order due date | sales | dates | Open | Manual or confirmed |
| salesOrders | salesNote | sales order note | sales | notes | Open | Manual or confirmed |
| salesQuotes | salesQuoteQuantity | quote quantity | sales | lines + amounts | Open | Manual or confirmed |
| salesQuotes | salesQuotePrice | quote price | sales | lines + amounts | Open | Manual or confirmed |
| salesQuotes | quotationExpiry | quotation expiry | sales | dates | Open | Manual or confirmed |
| salesQuotes | quotationNote | sales quote note | sales | notes | Open | Manual or confirmed |
| stockCounts | countCorrection | counted quantity | stores | stock | Pending · author only | Manual only |
| suppliers | supplierLeadTime | supplier lead days | buyer | planning | Check record | Manual or confirmed |
| suppliers | supplierContact | supplier contact | buyer | contactDetails | Check record | Manual only |
| suppliers | supplierPhone | supplier phone | buyer | contactDetails | Check record | Manual only |
| taxReturns | taxReviewNote | tax review memo | finance | notes | Draft | Manual or confirmed |
| warehouses | warehouseAddress | warehouse address | — | logistics | Check record | Manual only |
