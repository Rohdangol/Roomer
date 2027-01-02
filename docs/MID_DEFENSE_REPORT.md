# Mid-defense preparation report

Prepared on 2027-01-02 against the local PostgreSQL database. Demo data is labelled and separated from real verification claims.

## Added to PostgreSQL

| Record | ID | Details |
| --- | ---: | --- |
| Demo tenant | User 7 | `middefense.unverified@roomer.local`; email unverified. Login password is in `demo_assets/mid_defense/demo_credentials.txt` (local, ignored by Git). |
| Pending demo identity | Attempt 3 | Sample national ID `DEMO-NOT-VALID-001`; front and back are clearly marked `DEMO ONLY`. Awaiting admin review. |
| Demo room, Sanepa | Listing 8 | Lalitpur; NPR 12,000/month; Wi-Fi and Water Supply; approved and available; one photo. |
| Demo room, Kirtipur | Listing 9 | Kirtipur; NPR 22,000/month; Attached Bathroom and Laundry; approved and available; one photo. |
| Demo room, Tokha | Listing 10 | Kathmandu; NPR 28,000/month; Wi-Fi, Parking and Water Supply; approved and available; one photo. |

The three demo photos reuse existing approved listing photos. Their listing descriptions disclose this. Do not present these listings as actual vacant properties.

## Existing records ready for demonstration

- Verified owner: `ownerdai@gmail.com` (User 3; owner verification approved).
- Verified tenant: `tenantbhai@gmail.com` (User 2; identity approved).
- Admin: `admin@roomer.com` (User 1; superuser).
- Ten listings now exist in total. Agreements 1 and 2 are active; agreement 3 is scheduled. The scheduler activated agreement 2 on 2027-01-02.

## Local preparation

- `demo_assets/mid_defense/room_photos/` contains three sample room photos matching demo Listings 8–10.
- `demo_assets/mid_defense/identity_samples/` contains front and back dummy PNGs. Copies are also attached to pending identity Attempt 3 in private document storage.
- Django served HTTP 200 at `http://127.0.0.1:8000/`; PostgreSQL connection succeeded.
- Windows task `Roomer Mid Defense Agreement Scheduler` runs `manage.py activate_scheduled_agreements` every minute. A manual task run finished with result code 0.
- Leaflet CDN and Photon location API each returned HTTP 200 from this machine.

## Checklist still requiring manual work

- Set up separate Tenant, Owner and Admin browser profiles, then log in to each.
- Produce a genuinely completed rental agreement through the normal signed/approved workflow and elapsed rental dates. No completed agreement exists yet; existing active agreements were preserved.
- Keep VS Code and terminal open on presentation day, and rehearse the full workflow in the browser.
- Recheck the server, PostgreSQL, Windows task and internet shortly before presenting; their availability can change.

The sample assets and password file are ignored by Git. Database records and the Windows scheduled task are local to this machine.
