---
name: operate-live-game-events
description: Run timed events, seasons, sales and hotfixes in a live game from server-side configuration, with rehearsals, kill switches and fair compensation. Use when an event started at the wrong hour in some regions, players kept event items they should not have, a reward was granted twice, a launch overloaded login, or each change needs a store update. Not for designing currencies; see simulate-game-economies.
license: MIT
metadata:
  subcategory: production
  technologies: any
  stage: operate
  level: senior
  environment: live service backend, game client
  tools: remote config, dashboards
  outputs: event config schema, launch checklist, kill switches, compensation procedure
  related: simulate-game-economies, manage-feature-flag-lifecycle, implement-idempotency-keys, plan-deployment-rollbacks, handle-time-zones-and-calendars-correctly
  version: '1.0'
  provenance: original
---

# Operate live game events

End state: an event can be started, changed, extended or stopped in minutes without a client release, each reward is granted exactly once, and the team has rehearsed the failure as well as the launch.

## Workflow

1. **Ship content early and dormant.** Put assets and code in a normal client update weeks ahead, activated by server configuration. Check adoption first: starting while 30% are on the old version gives those players a broken event. Assume data miners will read whatever is in the package.
2. **Describe the event as data**: ID, start and end in UTC, eligible clients and regions, entry rules, reward table, shop items, and a *grace period* after the end for claiming.
3. **Let the server's clock decide.** Send the client a server timestamp and remaining seconds for its countdown. Device clocks are wrong or deliberately changed.
4. **Decide global or local start.** One global instant suits competitions and is simple. Local-time starts need the player's region fixed at entry, or travelling and changing the setting doubles daily rewards.
5. **Grant with idempotency.** Key every grant on `(player, event, reward, period)` with a unique constraint. Clients retry precisely when the servers are struggling.
6. **Prepare switches for each part**: entry, shop, matchmaking queue and reward claims separately. Being able to stop purchases while play continues is worth a lot.
7. **Rehearse in staging with the clock moved** across start, daily reset, end and grace end, using a copy of production-like accounts including old and extreme ones.
8. **Ramp up**: internal accounts, one small region or 5%, then everyone. Not on a Friday evening.

## During the event

| Watch | Act when |
|---|---|
| Login, claim and purchase error rates | Above the agreed limit for 5 minutes |
| Currency and items created per hour against forecast | More than about 2x the model: likely exploit; stop claims and look |
| Participation and completion | Far below plan on day 2: extend or ease it, never tighten |
| Support contacts by topic | Any new topic rising quickly |

## When it breaks

- Stop the leak first, say so publicly in the first hour, then investigate.
- **Taking back items is the last resort.** Remove only what was clearly exploited, with logs; let innocent beneficiaries keep small gains.
- Compensate by query over affected accounts, run as a dry run with a count that a second person approves, and grant through the same idempotent path.

## Paid content and randomness

Apple requires the odds of paid random items to be disclosed before purchase, and other stores and countries impose their own rules, some restricting or banning such sales, particularly to minors. The odds displayed must come from the same table that the server rolls. Get legal review for each market before launch, not only at first release.

## Pitfalls

- **Ending at midnight exactly** cuts off matches in progress. Close the entry first, finish the running ones, then settle.
- **All clients refresh at the start second** and flatten the backend. Prefetch the configuration, and add random delay.
- **Event currency left over.** Announce the conversion beforehand and automate it.
- **Leaderboards paid out before cheaters are removed.** Hold back for a review window.
- **Old event code left in place** interferes with next year's. Remove or archive after the grace period.

## Verify

- In staging, have a real player path walk through each phase on the released client build, and look at every screen, countdown and mail in two languages.
- Send each claim ten times in parallel. One grant.
- Flip each kill switch during the ramp, and measure the time until clients follow.
- Afterwards, reconcile granted rewards with the eligible list; differences are explained.

## References

- [App Store Review Guidelines: 3.1.1 in-app purchase](https://developer.apple.com/app-store/review/guidelines/)
- [Steam events and announcements](https://partner.steamgames.com/doc/marketing/event_tools)
