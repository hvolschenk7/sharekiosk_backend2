# Authorization Groups

ShareKiosk allows for segregation of duty of back-end staff using 'authorization groups'. The authorization mechanism
allows fine-grained control over the functionality that users have access to.

The main authorization groups that have been defined include (see [authorization_groups.xlsx](docs/authorization_groups.xlsx)
for full details):

## Broker Administrator

- Allows day-to-day administration of client profiles.
- Used as email distribution list for team members that should be informed about **announcements that are published
  by the exchange**.

## Trader

- Can create market orders (but not submit)
- Can create cash instructions (but not submit)
- Used as email distribution list for team members that should be informed about **manual trade approvals that are
  pending**.

## Authorised Representative

- Adds authorization to approve market order instructions for submission to the exchange.
- Used as email distribution list for team members that should be informed about **manual trade approvals that are
  pending**.

## Cash Administrator

- Adds authorization to approve cash instructions for submission to the exchange

## Registration administrators

- Used as an email distribution list for team members that should be informed about:
  - New client registrations
  - Approvals of new clients by the registry

- Does not provide any authorizations.

## System Administrator

- Can change authorization profiles
- Provides access to the Django administration site (**careful!!!**)

## Data Capturers

- Provides authorizations to capture basic client-related information.
- Not able approve client records, complete FICA verification, or modify sensitive client data
- Useful for outsourcing client on-boarding processes.
