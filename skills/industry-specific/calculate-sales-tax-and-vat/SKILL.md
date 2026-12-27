---
name: calculate-sales-tax-and-vat
description: Calculate and evidence US sales tax and EU VAT for online sales, covering nexus, sourcing, OSS and IOSS, rounding, exemptions and refunds. Use when deciding whether to use a tax engine, tax is computed by ZIP code, a reverse-charge invoice is needed, a marketplace also collects, or totals differ by a cent from the tax report. Not for discount order; see build-pricing-and-promotion-engine.
license: MIT
metadata:
  subcategory: commerce
  technologies: any
  stage: implement
  level: senior
  environment: commerce backend
  tools: tax engine api
  outputs: tax determination flow, evidence records, return reconciliation
  related: build-pricing-and-promotion-engine, build-shopping-cart-and-checkout, build-subscription-billing, handle-money-and-decimal-arithmetic, reconcile-financial-transactions
  version: '1.0'
  provenance: original
---

# Calculate sales tax and VAT

End state: each order line stores the jurisdictions, rate, taxability reason and evidence used, and the period total ties to the filed return.

Where you must register, and how a product is classified, are decisions for a tax adviser. Figures here were checked in December 2026 and change by legislation.

## Workflow

1. **Answer three questions separately, in this order:** are we obliged to collect here, is this product taxable here, and what is the rate? Most bugs come from jumping to the rate.
2. **Track obligation.** After *South Dakota v. Wayfair* (2018), US states can require collection from remote sellers on economic activity alone. Many use $100,000 in sales. The alternative 200-transaction test is disappearing: Illinois dropped it on 1 January 2026 and Kentucky on 1 August 2026. Keep running totals per state and alert at 80%.
3. **Classify products** with a tax code per variant. Clothing, food, software as a service and shipping differ by state and country.
4. **Resolve the full address** to jurisdictions. ZIP codes are postal routes and cross city and county lines; use rooftop geocoding, or the tax engine's address validation.
5. **Quote at checkout, commit at invoice or shipment, reverse on refund.** A refund uses the original rate and date.
6. **Store evidence** in the order: address used, jurisdiction breakdown, exemption certificate or VAT number check, engine version and transaction ID.

## EU consumer sales

- Cross-border B2C sales are taxed at the customer's country rate once EU-wide distance sales and digital services pass €10,000 a year. The One Stop Shop files these in a single return.
- Imported consignments up to €150 can use the Import One Stop Shop. The customs duty exemption at that value ended on 1 July 2026, when a temporary €3 duty per item category began. Add it to landed cost.
- B2B with a valid VAT number in another member state is normally reverse charged. Check VIES at order time, passing your own VAT number so that the response includes a consultation reference to keep as proof.

## Decisions

- **Buy or build:** build only when you sell one product type in one or two countries. Rates are the easy part; taxability rules, boundaries and holidays are not.
- **Prices including or excluding tax:** consumer prices in the EU include VAT. A single gross price across countries means your net varies with the rate; decide who absorbs it.
- **Marketplace sales:** the marketplace is typically the collector under US facilitator laws, and a deemed supplier in some EU cases. Record those sales, but do not collect twice.

## Pitfalls

- Rounding per line and per invoice give different totals. Use the method your return requires, and set the tax engine to match.
- Discounts funded by the seller reduce the taxable base; manufacturer coupons often do not.
- An engine timeout must not silently yield zero tax. Fall back to a cached rate for that address, flag the order, and correct it later.
- VIES outages are frequent. Do not reject the customer; charge VAT, or hold the order for re-check.
- Northern Ireland goods, the Canary Islands, Büsingen and similar territories do not follow their country's normal VAT treatment.

## Verify

- Build a fixture of 50 real addresses, including unincorporated areas and one ZIP spanning two cities, with expected rates from the state's own lookup tool.
- Refund an order after a rate change; tax returns to exactly zero.
- Sum committed transactions for a period and compare with the engine's report and the ledger's tax payable account.
- Disable the engine in staging and confirm orders are flagged.

## References

- [South Dakota v. Wayfair opinion](https://www.law.cornell.edu/supremecourt/text/17-494)
- [European Commission VAT One Stop Shop portal](https://vat-one-stop-shop.ec.europa.eu/index_en)
- [VIES VAT number validation](https://ec.europa.eu/taxation_customs/vies/)
- [Commission guidance on the low-value import duty](https://taxation-customs.ec.europa.eu/news/guidance-and-legal-text-temporary-flat-fee-low-value-imports-which-will-apply-until-1-july-2028-2026-06-08_en)
