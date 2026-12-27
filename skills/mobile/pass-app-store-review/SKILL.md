---
name: pass-app-store-review
description: Prepare an App Store or Google Play submission that meets current SDK, privacy, payment, account and testing rules, and answer a rejection well. Use when Apple cites guideline 2.1, 3.1.1, 4.3 or 5.1.1, ITMS-91053 arrives by email, Play blocks an update for target API or 16 KB pages, or a new Play account cannot reach production. Not for signing errors; see manage-ios-code-signing.
license: MIT
metadata:
  subcategory: quality
  technologies: app store connect, google play console, ios, android
  stage: release
  level: mid
  environment: ios and android
  tools: app store connect, play console, xcode, zipalign
  outputs: submission checklist, reviewer notes, rejection response
  related: manage-ios-code-signing, implement-play-billing, harden-mobile-app-security, conduct-privacy-impact-assessment, define-release-validation-gates
  version: '1.0'
  provenance: original
---

# Pass app store review

End state: technical gates are checked in CI, a reviewer can reach every feature without asking, and declarations match what the app does.

## Discover

Rules change several times a year. These were read on 26 December 2026; check the linked pages before relying on a date.

| Gate | Requirement |
|---|---|
| Apple SDK | Builds use Xcode 26 and an iOS 26 SDK or later since 28 April 2026. The iOS 27 SDK becomes required in April 2027 |
| Apple deployment target | iOS 13 or later since 9 September 2026 |
| Apple privacy manifest | Declared reasons for listed APIs, also in listed SDKs |
| Play target API | 36 for new apps and updates since 31 August 2026; Wear OS, TV and others differ |
| Play page size | Updates without 16 KB support are blocked from 1 February 2027 |
| Play Billing Library | Version 8 or later since 31 August 2026 |
| New personal Play accounts | 12 testers opted in for 14 continuous days before production access |

## Workflow

1. **Run the technical checks early**, on the release artifact. For page size, `zipalign -c -P 16 -v 4 app-release.apk` checks the packaging; the libraries themselves must also be built for it, including those inside SDKs.
2. **Give reviewers access** (Apple 2.1). Supply a demo account with data that does not expire or need an SMS code. Explain hardware, regional limits and any feature behind a flag. Keep the backend up.
3. **Account deletion.** If users can create an account, they can delete it in the app (Apple 5.1.1(v)). Google Play also wants a web link that works without reinstalling. Deactivation alone does not count.
4. **Payments.** Digital goods use in-app purchase, with exceptions that vary by storefront. Submit the purchases together with the first version that uses them, and include a working restore button.
5. **Login.** If you offer a third-party login as the main account, Apple 4.8 requires an equivalent privacy-focused option.
6. **Privacy answers.** Build a list of data collected by your code *and every SDK*. Fill in Apple's privacy labels and Play's Data safety form from the same list. Get permission before sharing personal data with third-party AI (Apple 5.1.2(i)).
7. **User content** (Apple 1.2) needs filtering, reporting, blocking and published contact details.
8. **Permission text** states the feature: "Scan receipts to add expenses", not "Camera access is needed".
9. **Plan for time.** Use phased or staged release, and hold the marketing date until approval.

## Answering a rejection

- Read the cited guideline and look at the attached screenshot, including device and OS version.
- If the reviewer missed something, reply with exact steps and a short video. A new build is not always needed.
- If the finding is right, fix it everywhere in the app, not only on the screen shown.
- Appeal when you believe the rule was misapplied, quoting its text. Keep it factual.

## Pitfalls

- **Filler text, dead links and buttons for unreleased features** are treated as an incomplete app.
- **Testing only on a phone.** iPhone apps are often reviewed on an iPad.
- **Hiding features from review** risks the whole developer account, not one version.
- **Changing app behaviour through downloaded code** violates Apple 2.5.2. Over-the-air fixes must stay within the reviewed purpose.
- **Several near-identical apps** trigger 4.3. Use one app with configuration.
- **Background location, SMS and all-files access** on Play need separate declarations that take extra review time.

## Verify

- A colleague outside the team installs the build and follows only the reviewer notes on a fresh device.
- Delete an account and confirm the data is gone or scheduled for deletion.
- Compare captured network traffic with the privacy declarations.
- Read App Store Connect's email warnings and Play's pre-launch report before submitting.

## References

- [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)
- [Apple upcoming requirements](https://developer.apple.com/news/upcoming-requirements/)
- [Play target API requirements](https://developer.android.com/google/play/requirements/target-sdk)
- [Play account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111)
