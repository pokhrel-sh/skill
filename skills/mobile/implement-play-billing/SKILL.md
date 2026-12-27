---
name: implement-play-billing
description: Implement Google Play Billing for one-time products and subscriptions with server verification, acknowledgement and entitlement sync. Use when purchases are refunded automatically after three days, users pay but get nothing, ITEM_ALREADY_OWNED appears, pending payments unlock content, or an upload is rejected for an old Billing Library version. Not for web or card payments; see integrate-payment-provider-safely.
license: MIT
metadata:
  subcategory: android
  technologies: kotlin, android, google play billing
  stage: implement
  level: senior
  environment: android
  tools: play console, play developer api, android studio
  outputs: billing client wrapper, server verification endpoint, rtdn handler, test matrix
  related: integrate-payment-provider-safely, build-subscription-billing, implement-entitlements-and-plans, receive-and-verify-webhooks, pass-app-store-review
  version: '1.0'
  provenance: original
---

# Implement Play Billing

End state: the server grants entitlements from verified purchase tokens, every purchase is acknowledged, and the app converges on the right entitlement whatever path the purchase took.

## Discover

- Library version. As of December 2026 the current release is 9.2.1. Play has stopped accepting new apps and updates on version 7 (deadline 31 August 2026, extension to 1 November 2026); version 8 is accepted until 31 August 2027.
- Whether entitlement is decided on the device today. If so, plan the server endpoint first.

## Workflow

1. **Build one client per process**, with pending purchases declared and reconnection automatic (version 8 and later):

   ```kotlin
   val client = BillingClient.newBuilder(context)
       .setListener(purchasesUpdatedListener)
       .enablePendingPurchases(
           PendingPurchasesParams.newBuilder().enableOneTimeProducts().build()
       )
       .enableAutoServiceReconnection()
       .build()
   ```

2. **Query `ProductDetails` before showing prices** and launch with those fresh objects. Since version 8 the response also lists unfetched products with a status code, so show why an item is missing.
3. **Attach `setObfuscatedAccountId`** with a one-way hash of your user ID. The server uses it to match a purchase to the right account.
4. **Handle state in one function** called from both the listener and `queryPurchasesAsync`. Grant only for `PURCHASED`. Show `PENDING` as waiting for payment.
5. **Verify on the server** with the Play Developer API, using the purchase token as the unique key. Store the grant and the token in one transaction, then acknowledge. Consumables are consumed instead, which also acknowledges.
6. **Call `queryPurchasesAsync` in `onResume`.** Purchases also come from promo codes, other devices, slow payment methods and interrupted sessions.
7. **Subscribe to Real-time Developer Notifications** and treat each as a hint: fetch the current state from the API, then update. Renewals, holds, refunds and revocations never reach the app otherwise.

## Pitfalls

- **Three days without acknowledgement means automatic refund and revocation.** For license testers the window is three minutes, so a missing acknowledgement shows up in testing.
- **Acknowledging before the entitlement is stored** leaves a paying user with nothing if the write fails. Store first.
- **Upgrades issue a new token.** Follow `linkedPurchaseToken` and invalidate the old one, or one user holds two grants.
- **Suspended subscriptions.** From 8.1 a query can include them; `isSuspended` means paused or payment declined, so do not grant access. Link to the subscriptions centre.
- **`queryPurchaseHistory` is gone** from version 8. Keep consumed purchases on your server, and use the Voided Purchases API for refunds.
- **`USER_CANCELED` is not an error** to report or retry.
- **Pricing from your own backend** drifts from what Play charges by region. Display the formatted price from `ProductDetails`.

## Verify

Use license testers on a build uploaded to a track with the same application ID.

- Kill the app right after payment. On reopening, the entitlement appears and is acknowledged once.
- Use the slow test card that approves, then the one that declines.
- Run upgrade, downgrade, cancel, grace period, account hold, and refund from the console.
- Buy, reinstall, and sign in as a different app user on the same Google account. Decide and test who gets access.
- Alert when any purchase stays unacknowledged for more than a few hours.

## References

- [Integrate the Google Play Billing Library](https://developer.android.com/google/play/billing/integrate)
- [Billing Library version deprecation](https://developer.android.com/google/play/billing/deprecation-faq)
- [Play Billing release notes](https://developer.android.com/google/play/billing/release-notes)
