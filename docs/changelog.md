# Changelog

This changelog is used to track all major changes to the ShareKiosk backend.


## v2.6.0 (UNRELEASED)

**Fixes**
- Fix static broker name reference in footer of template that is used to generate contract note PDFs.
- Remove unused `total_gain_perc` field from the `ClientPortfolioAPIViewV2` response.
- `ListClientOrdersAPIViewV2`: fall back to using `created` field if a `start_date` field is not available. This allows
  us to retrieve information for orders that were never submitted to the exchange (e.g. cancelled, failed, etc).

**Enhancements**
- Switch from using Travis-CI to GitHub Actions.
- Run pre-commit hooks on entire codebase and fix code style violations.
- Allow read-only requests to `ConnectionStatus`-related API calls. Prevents `NotAuthenticated` exceptions from being
  raised by the JavaScript polling routines if the user's session has expired (Resolves [#307](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/307)).
- Update all dependencies and resolve test regressions.
- Remove old `ArchivedHoldings` and `ArchivedTransaction` tables.
- Don't attempt to submit / cancel orders if security is not open for trading (Resolves [#306](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/306)).
- Add `set_fake_master_data` management command to anonymize client-related database records for pre-production systems.
- Implement a new `RecipientFilterEmailBackend` email backend that can be used to filter outbound emails based on
  recipient email addresses. See the `EMAIL_ALLOWLIST` configuration setting for details.
- Implement the `CLICKATELL_ALLOWLIST` configuration setting, which can be used to filter outbound text messages based
  on the recipient's cell phone number.
- Align denomination description for `FIXOrderBase.price`, `FIXOrderBase.last_price` and `FIXOrderBase.average_price`
  fields with new values used by exchange.
- Increase `MarketOrder.average_price` to 8 decimal places to align with the exchange's new FIX message format.
- Make `sharekiosk_backend.market` a tenant app as well to further segregate market data in the database.
- Add `FixMessageAuditApp` app for performing audits of the FIX messages that are transmitted by the exchange.
- Add `ORDER_HISTORY_TIMEFRAME` setting to configure the amount of order history that is loaded from the exchange (in
  days).


## v2.5.1 (2020-11-19)

**Enhancements**
- Added VAT on IPL in fee calculation (Resolves [#302](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/302)).

**Fixes**
- Use hard-coded `de-listed` status for de-listed securities. This is an interim solution to be deployed while the
  exchange works on a more permanent solution (Resolves [#299](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/299)).
- Fix filtering of Market Orders table (Fixes [#301](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/301)).
- Schedule registry syncs to take place between 7:05 and 16:55, while the 4AX registry systems are expected to be
  available, instead of only during market hours (Fixes [#304](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/304))


## v2.5.0 (2020-09-15)

**Enhancements**

- Add support for de-listed securities: don't include in market data status checks and exclude from portfolio and
  security listings in client portal.

**Fixes**

- `get_positions`: default to using `value` for `average_price` if the average price is not included in the response
  that is received from the registry (Fixes [#297](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/297)).
- Align with the registry's new schedule of only allowing write operations (e.g. Client syncs) on weekdays between 7am
  and around 4:55pm.
- Fix calculation of 12-month total deposit and withdrawal amounts on dashboard (Fixes [#298](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/298)).


## v2.4.0 (2020-09-01)

**Enhancements**

- Split Argo-specific FIX protocol tag and message type definitions from the standard FIX v4.4 definition.
- Lock cash when placing a trade based on the actual fee tables instead of at the maximum fee scale (Resolves [#288](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/288)).
- Prevent statement generation if client is not FICA compliant (Resolves [#292](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/292)).

**Fixes**

- Fix issue that prevented client contract notes from being generated / downloaded via the ShareKiosk backend (Fixes [#291](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/291)).
- Don't set `Client.registry_sync_time` if the initial sync to the registry fails (Fixes [#295](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/295)).
- Remove duplicate 'estate late' prefixes from client names (Resolves [#290](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/290)).


## v2.3.0 (2020-08-11)

**Enhancements**

- Bank detail change notifications are not sent when the branch or branch code are updated (Resolves [#283](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/283)).

**Fixes**

- Resolve issue that caused an exception to be raised when a new client, that has never held any share positions tries,
  to draw a statement (Fixes [#344](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/344)).


## v2.2.1 (2020-08-04)

**Fixes**

- Update Client syncing routines to obtain `client_id` from registry on subsequent syncs: registry does not provide
  the ID when the record is first created.
- Fix rendering of Account balances for Clients that have not been broker linked yet.
- Fix validation check to ensure that an existing Client ID cannot be changed as part of a sync with the registry.
- The registry insists on receiving various fields that are not really relevant for company and trust juristic person
  types: submit the Unix epoch as placeholder (1 January 1970) for `date_of_birth` and the residential address country
  for `nationality` and `country_of_domicile`.
- Add missing Transaction subtype `10` to type `5` for 'Broker Administration Fee'.


## v2.2.0 (2020-07-29)

**Fixes**

- Bump WTFIX dependency to v0.15.1 to fix pipeline hanging during shutdown.


## v2.2.0 (2020-07-29)

**Fixes**

- Fix parameter name in `GetAccTransactions` API call: `account_id` instead of `account`.
- Don't include cash instructions that have already been processed by the registry in the 'pending' category on the
 'Accounts' view if a sync with the registry has since taken place. Prevents deposits / withdrawals from being locked
 on the broker side for longer than necessary.
- Fix documents not showing correctly after upload (Fixes [#273](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/273)).

**Enhancements**

- Detect Transaction records that have been modified by the registry using the `updated_at` field instead of
  `transaction_date`.
- Add `on_commit` to ensure that cash instructions, and market order submissions and cancellations, are only submitted
  after the DB record has been updated. This ensures that the Dramatiq task will always have the most up to date
  instance status available.
- Only validate available cash the first time that a `CashInstruction` is created - avoids 'insufficient funds'
  validation errors on the instruction's status transitions.
- Added client notifications when bank details are changed  (Fixes [#238](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/238))


## v2.1.0 (2020-07-27)

**Enhancements**

- Parameterize API calls to reduce response payload size: `accounts`, `positions`, `transactions`.
- Change 'last sync' label on Account and Position views to 'last change'; and adapt query to check Transaction modified
times as well on Account view.

**Fixes**

- Don't convert to 6 decimal places when importing Account and Position balances from registry (Fixes [#278](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/278)).
- Fix rendering of client names in the Market Order list (Fixes [#275](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/275)).
- Fix Fee admin page to allow searching by Account ID.
- Fix Position admin page to allow searching by Account ID.


## v2.0.1 (2020-07-26)

**Enhancements**

- Update django-file-upload to latest available version.
- Switch to linking ExecutionReports to Accounts instead of Clients (Resolves [#269](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/269)).
- Add support for showing various 'share related' transactions on the client statement that affect the total number of
  shares held.

**Fixes**

- Switch to using django-crispy-form's new `ClearableFileInput` widget (Fixes [#259](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/259)).
- Update processing of ExecutionReports to make use of Account ID instead of Client ID.


## v2.0.0 (2020-07-25)

**Enhancements**

- Add support for the new 4AX registry system.
- Add Dramatiq actor results and exceptions as extra parameters when logging errors to Sentry.
- Use '__' as django-tables accessor-separator instead of the deprecated '.' - see: https://django-tables2.readthedocs.io/en/latest/pages/CHANGELOG.html#id4
- Make dividends withholding tax field optional, with a safe default of '20'.
- Drop support for all 'version 1' legacy REST API's that provided backwards compatibility for the Zanibal system.
- Refactor handling of Redis data structure stores: use REDIS_TASK_QUEUE_URI for message processing to ensure that
  messages are not inadvertently expired from Redis before they can be processed.
- Switch to using globally defined Redis connection pools.
- Changed to the new UniqueConstraints in Django 2.2 (Resolves [#241](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/83)).
- Auto-generate an Account for a Client as soon as registry syncing is enabled for that client (Resolves [#252](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/252)).
- Added FICA compliance checks to various client-facing API paths.

**Fixes**

- Resolve regression caused by Django 2.2 that result in market order status display text not rendering as expected (Fixes [#236](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/236)).
- Set missing `__hash__` reference for `AddressModel` to ensure that all address types are hashable (Fixes [#241](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/241)).
- Replace references to non-existent `country_of_domicile` field on `Client` model with `juristic_person.residential_address.country`.
- Fix date of death being overwritten when a client edits their profile (Fixes [#324](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/324)).
- Fix contract note emails not being sent for market orders (Fixes [#256](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/256)).
- Get client ID from registry when syncing client accounts that are pending approval by registry (Fixes [#257](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/257)).
- Also invoke new `get_accounts` task when refreshing a Client's account or portfolio details via the backend (Fixes [#255](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/255)).
- Implement workaround for flaky Dramatiq pipeline execution (Fixes [#260](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/260)).
- Fix generation of client statements based on new data models (Fixes [#262](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/262)).


## v1.16.0 (2020-03-26)

**Fixes**

- Fix calculations for Investor Protection Levy (IPL) when estimating fees for trades (Fixes [#234](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/234)).

**Enhancements**

- Update dependencies to the latest available versions.
- Activate Sentry logging for WTFIX pipeline.
- Log all errors and Dramatiq message failures to Sentry.
- Filter spammy RateLimitExceeded Sentry events. Message failures will still be logged once retries are exhausted.


## v1.15.0 (2020-03-02)

**Enhancements**

- Add support for showing the 'Investor Protection Levy' separately on contract notes.
- Remove full stop after username in registration confirmation emails to avoid confusion (Fixes [#229](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/229)).
- Add support for 4AX's new fee schedule effective 2 March 2020 (Resolves [#231](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/231)).


## v1.14.3 (2020-01-27)

**Fixes**

- Use the Redis instance that has been dedicated for use by Dramatiq to maintain Dramatiq's rate limiters. This avoids
  potential issues that could be caused if the keys were to expire as part of the other Redis instances' LRU policies.
- Change logging config so that more of the configured loggers propagate to the root logger. This should ensure that
  errors are emitted to Sentry. See: https://docs.python.org/3.7/library/logging.html#logging.Logger.propagate
- Show info message if no chart data is available via the 'api/v1/market_data/' API instead of raising an exception.


## v1.14.2 (2019-12-16)

**Fixes**

- Add missing dependency on 'faker' for production environment (used to generate temporary user passwords).
- Fix issue that prevents the 'next trading day' from being calculated incorrectly if the order was received after
  hours and there are public holidays to follow (Fixes [#228](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/228)).
- Capture pipeline-related exceptions to Sentry (Fixes [#226](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/226)).


## v1.14.1 (2019-11-27)

**Fixes**

- Tweak logging settings.
- Update dependency on WTFIX to v0.14.1 to fix a bug in the `SeqNumManagerApp` app that prevented gap-fills from working
  as expected.


## v1.14.0 (2019-11-19)

**Fixes**

- Remove superfluous configuration settings.
- Configure database credentials using .env file.
- Use string 'None' as default for the `TaxID` field when communicating with the registry API's (Fixes [#224](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/224))

**Enhancements**

- Update package dependencies to latest available versions.
- Switch to showing statistics on dashboard on rolling 12-month basis instead of 90-days.
- Performance optimisation: switch to using async-based Redis commands in all WTFIX pipeline apps.
- Ensure that Redis pool connections are closed properly when the relevant pipeline apps are stopped.
- Set logging level based on DJANGO_LOG_LEVEL environment variable.
- Apply pipeline config changes required by WTFIX version 0.14.0.
- Remove dependency on unsync in favour of standard Python asyncio.
- Use WTFIX's new `connection_manager` for switching between connections and protocols.


## v1.13.1 (2019-10-10)

**Fixes**

- Only process transactions that have occurred within the last 365 days when the scheduled `get_transactions` task
  is run (Resolves [#222](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/222)).


## v1.13.0 (2019-10-07)

**Fixes**

- Switch from using `created` to `start_date` for determining whether an order will have been entered into the registry
  yet, and if shares or cash should still be locked for the order on the broker side (Resolves [#220](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/220)).

**Enhancements**

- Implement public holiday calendar (Resolves [#135](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/135)).


## v1.12.2 (2019-09-19)

**Fixes**

- Use `CashInstruction.id` as reference number when making deposits or withdrawals to ensure that the corresponding
  `Transaction.trade_id` will always be unique.
- Generate unique `trade_id`s for historical `Transaction` records that do not have one assigned. (Resolves [#218](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/218)).
- Check if there are FIX messages in the processing queue before re-queueing Dramatic workers: reduces the number of
  `RateLimitExceeded` exceptions that are raised and reported to Sentry.


## v1.12.1 (2019-09-09)

**Fixes**

- Reduce dependency on clocks between backend and exchange systems being in sync when updating order status (Resolves [#215](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/215)).
- Don't send account activation email unless account has been marked as FICA compliant (Resolves [#166](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/166)).
- Fixed an issue where all of the Dramatiq tasks where inadvertently sharing the same `ConcurrentRateLimiter`, which
  severely limits performance.
- Don't insist on the FIX message processing queue for Security trading status updates to be emptied by the last
  Dramatiq task. Updates are received every minute so we can afford to wait for the next batch in order to complete
  processing all messages.
- Switch from 'while' to 'do while' loop for processing FIX message queues - increases the chance that the queue will
  be flushed completely by the current Dramatiq task.


## v1.12.0 (2019-09-04)

**Fixes**

- Remove the remainder of the legacy Zanibal objects.
- Fix merge conflict: duplicate `_send_team_manual_approval_required_notification` method.
- Format auto-approve thresholds to two decimal places in approval emails.
- Handle `TypeError` that would occur when trying to determine the 'good till date' value for a `MarketOrder` if the
  `expire_date` had not been set for that order.
- Align defaulting of `time_in_force` and `expire_date` fields between Django views and DRF API's when submitting
  a new `MarketOrder`.
- Add custom version of [django_dramatiq](https://github.com/Bogdanp/django_dramatiq) with more filter options for
  finding Dramatiq Tasks in the admin interface.
- Display date of last fill / partial fill on contract notes instead of the order's `transact_time` (Fixes [#294](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/294)).
- Fix amount of shares that remain locked after a partially filled order is cancelled and before the next registry
  sync occurs (Fixes [#204](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/204)).
- Fix errors that would occur when sending text messages due to some undocumented changes to the Clickatell APIs (Fixes [#208](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/208)).
- Update office address displayed on client contact notes.
- Add missing VAT number fields to client detail view for Companies / Trusts (Fixes [#211](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/211)).
- Fix 'None' client names in reports where client middle name was missing (Fixes [#213](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/213)).

**Enhancements**

- Switch to using [sentry-dramatiq](https://github.com/jmagnusson/sentry-dramatiq) for Sentry / Dramatiq integration
  (Resolves [#198](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/198)).
- Switch to using the new unified Sentry SDK (Resolves [#199](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/199)).
- Allow 'pending' orders to be changed back to 'booked' without enforcing order validity checks. This is a workaround to
  allow orders that are stuck in the 'pending' status to be approved again and re-submitted to the market.
- Switch from parallel processing to sequential processing of selected FIX messages in various Dramatiq tasks (Resolves
  [#160](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/160), [#194](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/194)).
- Prevent more than one email from being sent within any given 5-second window (Resolves [#201](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/201)).
- Workaround: add 30-second delay to `clients.tasks.send_contract_note()` to allow time for WTFIX to create the `Fee`s
  that are related to an order when the order is updated in the database. Reduces 'No fees exist for order...'
  exceptions reported in Sentry.
- Added All Users report.
- Added date format hint to various reports.
- Added client's middle name to various reports.


## v1.11.3 (2019-08-15)

**Fixes**

- Add support for new Registry transaction with reporting code 'Interest Allocation Adj', which appears to be used to
  make interest allocation corrections at the registry.
- Fix `TypeError` on `check_auto_approve` check (Fixes [#191](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/191)).
- Fix contract note PDF page layout that runs over two pages, instead of rendering on a single page, for buy side
  transaction that include STT.
- Incorporate fixes to the custom [fix/staticfiles](https://github.com/jcass77/django-tenants/tree/fix/staticfiles)
  branch of django-tenants. Please re-install the django-tenants package via pip to get the latest version.
- Remove legacy Zanibal models. Note that, after migrations have been run, the related `ContentTypes` need to be
  deleted manually with `ContentType.objects.filter(app_label='zanibal').delete()`.
- Update package dependencies to the latest available versions.
- Drop support for Python 3.6
- Remove deprecated custom `RedisHandler` logger for logging to a Redis queue - was only used during Zanibal migrations.
- Add permission checks for files in '/media' folder (Resolves [#193](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/193)).
- Sort the list of options that are displayed in various filter dropdowns in alphabetical order.
- Fixed an issue that prevented staff users from resetting their passwords using the standard Django 'reset password'
  features on the ShareKiosk backend.


## v1.11.2 (2019-08-09)

**Fixes**

- Fix `TypeError` on `is_contract_note_ready` check (Fixes [#186](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/186)).
- Fix `TypeError` on `_send_contract_note_email` (Fixes [#187](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/187)).
- Ensure that the correct stylesheet is applied when rendering the PDF attachments for contract note emails. Resolves
  several formatting issues with contract notes that are emailed out to clients.
- Use a more descriptive, case specific, file name when emailing out attachments.
- Fix calculation of the 'Transaction total' value that is displayed in contract notes that are emailed out to clients.
- Moved database-dependent `MarketOrder.save()` checks to Dramatiq actors and `on_commit` hooks. Resolves
  DB instance creation timing issues. (Fixes [#190](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/190)).
- Fix permission object name for viewing market order details.
- Fix issue where staff Users could not download statements or contract note PDFs.


## v1.11.1 (2019-08-04)

**Fixes**

- Relax requirement for VAT and tax numbers to be unique.


## v1.11.0 (2019-08-04)

**Fixes**

- Fix URL tag for application icon on mobile devices.
- Fix issue whereby manual confirmation emails would incorrectly show a price variance even if the threshold was not exceeded.

**Enhancements**

- Add a 'VAT number' field to the Client record.
- Tax and VAT numbers now need to be unique, and can only be linked to one client at a time.
- Add confirmation prompt that is displayed before submitting, approving, or cancelling market orders and cash instructions.
- Add a `MarketOrder` detail view that contains all available information relating to an order.
- Add ability to generate a Contract Note in PDF format once an order has been completed. These are also emailed out to
  clients automatically as soon as the order has been completed.
- Add ability to cancel pending cash instructions that have not been submitted to the registry yet.
- Increase font sizes on 'Statement' and 'Contract Note' PDFs to make them easier to read.
- Optimization: email messages are now queued in a Redis instance before being mailed out via a Dramatiq task.


## v1.10.0 (2019-07-28)

**Fixes**

- Start to remove legacy Zanibal code and configuration.
- Lock shares and cash for orders that are created after the market closes, but before the next registry sync takes place (Fixes [#173](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/173)).
- Resolve deadlock situations that could occur when a `MarketOrder` is auto-approved (Fixes [#179](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/179)).
- Don't serialize alternate contact information if empty (Fixes: [#286](https://github.com/a-trade-brokerage/sharekiosk-portal/issues/286)).
- Fix API for updating client records via portal so that `AlternateContact` instances are deleted if all alternate contact fields are empty.

**Enhancements**

- Added bash scripts for backing up site-related files.
- Add commas to large numbers that are shared via text message to make them easier to read.
- Increase timeout for sending text messages from 10 to 30 seconds to make timeouts less likely.
- Fall back to showing time of most recent change to `MarketOrder` if `transact_time` is not available in table views.
- Standardise output of date and time in all status messages to 'H:M:S on Y-m-d'.
- Show absolute change in effective commission earned percentage on dashboard view instead of expressing the change
  itself as a percentage.
- Set default status text for newly created `CashInstruction`s and `MarketOrder`s.
- Send emails asynchronously via Dramatiq (Resolves [#174](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/174)).
- Increase number of retries for SMS and email sending to 8 (i.e. 63.75 minutes total) to make message sending more robust.
- Make subject lines of email notifications more descriptive.


## v1.9.0 (2019-07-20)

**Fixes**

- Wait until account has been broker linked (i.e. an `account_id` has been provided) before sending account activation email (Resolves [#166](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/166)).
- Ignore cents when applying fee table calculations for a particular trade value (Fixes [#169](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/169)).
- Fix calculation of change percentages in dashboard view.

**Enhancements**

- Rename project / repository to utilise the new 'ShareKiosk' branding.
- Use the maximum fee scale by default when calculating fee estimates to align with exchange's approach for locking cash.
- Auto-approve market orders that fall within a pre-configured threshold relative to the reference price or estimated trade value (Resolves [#170](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/170)).
- Add 'All client account numbers' report.


## v1.8.1 (2019-07-09)

**Fixes**

- Fix TypeError in `registry.tasks._is_online()` (Fixes [#165](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/165)).


## v1.8.0 (2019-07-04)

**Fixes**

- More aggressive retries for Dramatiq tasks that fail due to errors when interacting with the registry (Resolves [#163](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/163)).
- Add Dramatiq task failure logging for high priority / critical tasks.
- More sensible limits for retrying market-related Dramatiq tasks.
- Incorporate upstream fixes in WTFIX v0.12.3 (Fixes [#161](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/161)).

**Enhancements**

- Add filter to `OrderMassStatusRequest` and `TradeCaptureReportRequest` to only request updates for the last four weeks (Resolves [#133](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/133)).


## v1.7.0 (2019-06-27)

**Fixes**

- Fix AttributeError that occurred when sending some order expiration emails (Fixes [#155](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/155)).
- Fix date range selection for doing cash Transaction reconciliations (Fixes [#157](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/157)).

**Enhancements**

- Add SQL Explorer report for providing the fee breakdown for each completed trade.


## v1.6.3 (2019-06-23)

**Fixes**

- Handle exception that occurs if new Clients, without zanibal_id's assigned, try to update their profiles via the portal. (See [#280](https://github.com/a-trade-brokerage/atrade-portal/issues/280)).


## v1.6.2 (2019-06-23)

**Fixes**

- Generating a statement for a Client for which Holdings has not been pulled yet no longer raises an exception (Fixes [#153](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/153)).

**Fixes**


## v1.6.1 (2019-06-22)

**Fixes**

- Sort list of securities returned by `api/v1/securities/` API.
- No longer necessary to do gap-fills for security trading history using new charting package.
- Update `api/v1/market_data/` API so that JSON results are returned in the correct types from the outset.


## v1.6.0 (2019-06-21)

**Enhancements**

- Convert `api/v1/market_data/` for use with Highcharts.com based charts.


## v1.5.0 (2019-06-21)

**Enhancements**

- Distinguish between order cancellations and order expiration when sending status change notification emails (Resolves [#101](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/101)).
- Now sends a notification SMS when an order expires.
- Changed `api/v1/portfolio/` API to include portfolio totals.

**Fixes**

- Ensure that 'environment' variable is set for Sentry errors that are logged via Dramatiq.
- Some minor UI layout changes for mobile devices (Fixes [#150](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/150)).
- Align searchable fields on 'FIC Inbox' page with those on 'Clients' page.
- Fix issue where Client ID number was not being rendered in the Client header on iPhone devices.
- Change sort order of Client records in 'FIC Inbox' so that the most recent registration appears at the top.
- Don't show security holdings with zero balances (Fixes [#277](https://github.com/a-trade-brokerage/atrade-portal/issues/277)).


## v1.4.2 (2019-06-19)

**Fixes**

- Fix TypeError on cancelled buy order fee calculation.
- Make API for requesting market status publicly accessible - no longer requires authentication.


## v1.4.1 (2019-06-19)

**Fixes**

- Fix rendering of loader spinner in Safari (Fixes [#26](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/26)).
- Only allow manual syncing with registry if Client account has been broker-linked already. (Fixes [#145](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/145)).
- Fix releasing of locked shares / cash when cancelling orders that were submitted on prior days (Fixes [#142](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/142)).
- Generated a new, simplified, favicon icon set.
- Fix order cancellations not being processed if submitted after hours (Fixes [#147](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/147)).


## v1.4.0 (2019-06-18)

**Enhancements**

- Add ability to refresh individual client records from registry directly in the back-end (i.e. pull_holdings / get_transactions).

**Fixes**

- Fix parsing of data structure returned by Clickatell to report message delivery errors.


## v1.3.0 (2019-06-18)

**Fixes**

- Fix authorisation object name (Fixes [#138](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/138)).

**Enhancements**

- Add badges and icons for highlighting failed market orders.
- Sort market orders by creation timestamp (Resolves [#139](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/139)).


## v1.2.0 (2019-06-18)

**Enhancements**

- Add support for injecting proprietary Argo tags in 'login' FIX admin message.
- Add 'about' page and references to 'ShareKiosk' engine on landing page.
- Add ability to submit cancellation requests and approvals for failed orders (Resolves [#136](https://github.com/a-trade-brokerage/sharekiosk_backend/issues/136)).


## v1.1.0 (2019-06-15)

**Fixes**

- Fix VWAP calculation in portfolio API view.

**Enhancements**

- Add company and trust names and client number to list of searchable client attributes.


## v1.0.0 (2019-06-14)

First official release.
