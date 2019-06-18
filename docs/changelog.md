# Changelog

This changelog is used to track all major changes to A-Trade backend.

## v1.3.1 (UNRELEASED)

**Fixes**

- Fix parsing of data structure returned by Clickatell to report message delivery errors.
- Fix releasing of locked shares / cash when cancelling orders that were submitted on prior days (Fixes [#142](https://github.com/pallidus-fintech/atrade_backend/issues/142)).

## v1.3.0 (2019-06-18)

**Fixes**

- Fix authorisation object name (Fixes [#138](https://github.com/pallidus-fintech/atrade_backend/issues/138)).

**Enhancements**

- Add badges and icons for highlighting failed market orders.
- Sort market orders by creation timestamp (Resolves [#139](https://github.com/pallidus-fintech/atrade_backend/issues/139)).

## v1.2.0 (2019-06-18)

**Enhancements**

- Add support for injecting proprietary Argo tags in 'login' FIX admin message.
- Add 'about' page and references to 'ShareKiosk' engine on landing page.
- Add ability to submit cancellation requests and approvals for failed orders (Resolves [#136](https://github.com/pallidus-fintech/atrade_backend/issues/136)).

## v1.1.0 (2019-06-15)

**Fixes**

- Fix VWAP calculation in portfolio API view.

**Enhancements**

- Add company and trust names and client number to list of searchable client attributes.

## v1.0.0 (2019-06-14)

First official release.
