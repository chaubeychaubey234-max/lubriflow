# Field editing permissions

The shared editor offers 76 operations across 27 record types. 50 support confirmation workflows and 26 require manual entry.

Administrators are included in every row. Ownership, company permissions, document state, date locks and downstream activity still apply. Workflow eligibility requires the underlying grant and an enabled workflow. Specialist forms, personal notes and corrections are outside these counts.

| Collection | Grant | Field label | Additional roles | Visibility | State | Mode |
|---|---|---|---|---|---|---|
| assets | assetLocation | asset location | finance | notes | Active | Manual or confirmed |
| bankStatements | bankMemo | bank review memo | finance | notes | Unreconciled | Manual or confirmed |
| bins | binAddress | bin address | stores | logistics | Check record | Manual or confirmed |
| bins | binTitle | bin name | — | identity | Check record | Manual only |
| branches | branchAddress | branch address | — | logistics | Check record | Manual only |
| branches | branchTitle | branch name | — | identity | Check record | Manual only |
| contracts | contractMemo | contract memo | — | notes | Check record | Manual or confirmed |
| costCentres | centreAddress | cost centre address | — | logistics | Check record | Manual or confirmed |
| costCentres | centreTitle | cost centre name | — | identity | Check record | Manual only |
| customers | customerAddress | customer address | sales | logistics | Check record | Manual only |
| customers | customerDays | customer credit days | finance | purchasingTerms | Check record | Manual only |
| customers | customerPhone | customer phone | sales | contactDetails | Check record | Manual or confirmed |
| financeBudgets | budgetMemo | budget memo | finance | notes | Check record | Manual or confirmed |
| financeSchedules | scheduleMemo | schedule memo | finance | notes | Active | Manual or confirmed |
| invoices | billNote | bill note | finance | notes | Pending match or Exception | Manual or confirmed |
| items | itemCategory | item category | buyer | catalogue | Check record | Manual or confirmed |
| items | itemGrade | item grade | buyer | grade | Check record | Manual or confirmed |
| items | itemLeadTime | item lead days | buyer | planning | Check record | Manual or confirmed |
| items | itemTitle | item name | buyer | identity | Check record | Manual only |
| items | itemSku | item sku | buyer | identity | Check record | Manual only |
| items | itemSpecification | item specification | buyer | catalogue | Check record | Manual or confirmed |
| items | itemMinimum | minimum order | buyer | planning | Check record | Manual or confirmed |
| items | itemPack | pack size | buyer | planning | Check record | Manual or confirmed |
| items | itemReorder | reorder point | buyer | planning | Check record | Manual or confirmed |
| items | itemTarget | target stock | buyer | planning | Check record | Manual or confirmed |
| orders | draftTerms | delivery terms | buyer | logistics | Draft | Manual or confirmed |
| orders | draftDestination | destination | buyer | logistics | Draft | Manual or confirmed |
| orders | draftDispatch | dispatch method | buyer | logistics | Draft | Manual or confirmed |
| orders | draftBillingAddress | order billing address | buyer | orderAddresses | Draft | Manual only |
| orders | draftContact | order contact | buyer | contactDetails | Draft | Manual only |
| orders | draftDeliveryAddress | order delivery address | buyer | orderAddresses | Draft | Manual only |
| orders | draftOrderDue | order due date | buyer | dates | Draft | Manual or confirmed |
| orders | draftOrderDescription | order line description | buyer | lines + amounts + lineDescriptions | Draft | Manual or confirmed |
| orders | draftNote | order note | buyer | notes | Draft | Manual or confirmed |
| orders | draftPaymentDays | order payment days | buyer | purchasingTerms | Draft | Manual only |
| orders | draftPaymentTerms | order payment terms | buyer | purchasingTerms | Draft | Manual only |
| orders | draftOrderPrice | order price | buyer | lines + amounts | Draft | Manual or confirmed |
| orders | draftOrderQuantity | order quantity | buyer | lines + amounts | Draft | Manual or confirmed |
| orders | draftReference | order reference | buyer | references | Draft | Manual or confirmed |
| paymentProposals | proposalNote | payment proposal note | finance | notes | Pending review · author only | Manual or confirmed |
| paymentProposals | proposalSchedule | payment schedule | finance | dates | Pending review · author only | Manual or confirmed |
| prices | priceReference | price agreement reference | buyer | references | Check record | Manual only |
| productionOrders | productionNote | production note | production | notes | Draft | Manual or confirmed |
| productionOrders | productionSize | production quantity | production | stock | Draft | Manual or confirmed |
| projects | projectMemo | project memo | finance | notes | Check record | Manual or confirmed |
| quotes | quoteLead | quoted lead days | buyer | planning | Received · author only | Manual only |
| quotes | quotePaymentDays | quoted payment days | buyer | purchasingTerms | Received · author only | Manual only |
| quotes | quoteExpiry | supplier quote expiry | buyer | quoteValidity | Received · author only | Manual only |
| quotes | quoteNote | supplier quote note | buyer | notes | Received · author only | Manual or confirmed |
| receipts | inspectionNote | inspection note | quality stores | notes | Inspection hold or Quality hold | Manual or confirmed |
| requisitions | requestDepartment | request department | requester buyer | department | Pending · author only | Manual or confirmed |
| requisitions | requestNote | request note | requester buyer | notes | Pending · author only | Manual or confirmed |
| reservations | reservationNote | reservation note | stores | notes | Active | Manual or confirmed |
| rfqs | rfqDeadline | rfq deadline | buyer | dates | Open | Manual or confirmed |
| rfqs | rfqNote | rfq note | buyer | notes | Open | Manual or confirmed |
| salesOrders | salesOrderDescription | sales line description | sales | lines + amounts + lineDescriptions | Open | Manual or confirmed |
| salesOrders | salesDue | sales order due date | sales | dates | Open | Manual or confirmed |
| salesOrders | salesNote | sales order note | sales | notes | Open | Manual or confirmed |
| salesOrders | salesOrderPrice | sales order price | sales | lines + amounts | Open | Manual only |
| salesOrders | salesOrderQuantity | sales order quantity | sales | lines + amounts | Open | Manual or confirmed |
| salesQuotes | quotationExpiry | quotation expiry | sales | dates | Open | Manual or confirmed |
| salesQuotes | salesQuotePrice | quote price | sales | lines + amounts | Open | Manual or confirmed |
| salesQuotes | salesQuoteQuantity | quote quantity | sales | lines + amounts | Open | Manual or confirmed |
| salesQuotes | salesQuoteDue | sales quote due date | sales | dates | Open | Manual or confirmed |
| salesQuotes | salesQuoteDescription | sales quote line description | sales | lines + amounts + lineDescriptions | Open | Manual or confirmed |
| salesQuotes | quotationNote | sales quote note | sales | notes | Open | Manual or confirmed |
| stockCounts | countCorrection | counted quantity | stores | stock | Pending · author only | Manual only |
| suppliers | supplierAddress | supplier address | buyer | logistics | Check record | Manual only |
| suppliers | supplierContact | supplier contact | buyer | contactDetails | Check record | Manual only |
| suppliers | supplierCreditDays | supplier credit days | buyer | purchasingTerms | Check record | Manual only |
| suppliers | supplierLeadTime | supplier lead days | buyer | planning | Check record | Manual or confirmed |
| suppliers | supplierPhone | supplier phone | buyer | contactDetails | Check record | Manual only |
| suppliers | supplierTerms | supplier terms | buyer | purchasingTerms | Check record | Manual only |
| taxReturns | taxReviewNote | tax review memo | finance | notes | Draft | Manual or confirmed |
| warehouses | warehouseAddress | warehouse address | — | logistics | Check record | Manual only |
| warehouses | warehouseTitle | warehouse name | — | identity | Check record | Manual only |
