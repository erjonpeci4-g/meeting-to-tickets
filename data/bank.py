"""Everything the 30 test meetings are built from, with the right answers.

The team works on "Fatura", a made-up invoicing app for small businesses in Kosovo.
People: Arta (product), Blerim (backend), Drita (frontend), Genc (ops/QA), Lena (design).

BACKLOG: tickets that already exist in the tracker before the first meeting.
DUP_TASKS: tasks people raise in meetings that are already in the backlog, worded differently (two wordings each).
NEW_TASKS: tasks that are not in the backlog. Some come up again in a later meeting, and by then
           they should be found as duplicates of the ticket created the first time.
WONT_DO: ideas raised as tasks that the approver rejects. When they come up again, the agent's memory
         should say they were rejected before.
DISTRACTORS: things said in meetings that are not tasks (done work, chat, vague wishes, questions).
"""

BACKLOG = [
    # duplicates of tasks raised in meetings
    ('T-101', 'Invoice PDF export cuts off long item names', 'Item names longer than ~40 characters are truncated in the PDF.'),
    ('T-102', 'Two-factor authentication for admin accounts', 'Admins should log in with a second factor (TOTP).'),
    ('T-103', 'Payment reminder emails land in spam', 'Gmail and Outlook flag our reminder emails as spam. Check SPF/DKIM.'),
    ('T-104', 'Apply new VAT rate to new invoices', 'The VAT rate changes from January; new invoices must use it.'),
    ('T-105', 'Invoice list is slow for accounts with thousands of invoices', 'The invoices page loads everything at once.'),
    ('T-106', 'Albanian translation of the settings page', 'Settings is still English-only.'),
    ('T-107', 'Nightly database backup fails without alerting', 'The backup cron failed twice and nobody noticed.'),
    ('T-108', 'Upgrade Django to 5.2 LTS', 'We are on 4.2, which loses support soon.'),
    ('T-109', 'Export customer list to CSV', 'Users want to download their clients as a spreadsheet.'),
    ('T-110', 'Due dates off by one day in other time zones', 'Dates are stored in local time instead of UTC.'),
    ('T-111', 'Rate limiting for the public API', 'One integration can overload the API.'),
    ('T-112', 'Onboarding checklist for new accounts', 'A getting-started list: add logo, first client, first invoice.'),
    ('T-113', 'Recurring invoices fail on 29 February', 'Monthly recurring invoices crash on leap days.'),
    ('T-114', 'Audit log of invoice edits', 'Record who changed an invoice, what and when.'),
    ('T-115', 'Invoice editor is broken on mobile', 'The editor table overflows on small screens.'),
    # similar topics but different work (hard negatives) and unrelated tickets
    ('T-116', 'Add company logo to invoice PDF', 'Let users upload a logo that appears on the PDF header.'),
    ('T-117', 'Backup codes for two-factor authentication', 'Users who lose their phone need one-time backup codes.'),
    ('T-118', 'Email payment receipts to clients', 'Send a receipt when an invoice is marked paid.'),
    ('T-119', 'Weekly revenue summary email for owners', 'A Monday email with last week\'s totals.'),
    ('T-120', 'Move file storage to S3', 'Attachments are on the app server disk.'),
    ('T-121', 'Add Stripe as a payment provider', 'Card payments through Stripe.'),
    ('T-122', 'Client portal for paying invoices online', 'Clients open a link and pay.'),
    ('T-123', 'Better search on the products page', 'Search should match partial names and SKUs.'),
    ('T-124', 'Remove unused feature flags', 'About 20 flags are always on.'),
    ('T-125', 'Accessibility review of the signup form', 'Labels, contrast and keyboard use.'),
    ('T-126', 'Set up error tracking with Sentry', 'Frontend and backend errors in one place.'),
    ('T-127', 'Archive invoices older than ten years', 'Legal retention is ten years.'),
    ('T-128', 'Bulk delete draft invoices', 'Select many drafts and delete them.'),
    ('T-129', 'Support EUR, USD and CHF on invoices', 'Some clients bill in foreign currencies.'),
    ('T-130', 'Unit tests for the tax module', 'The VAT code has almost no tests.'),
]

# (task id, backlog ticket it duplicates, owner, [first wording, second wording])
DUP_TASKS = [
    ('D01', 'T-101', 'Blerim', ['Clients complain that long product names get chopped off in the PDF invoices.',
                                'The PDF still truncates item descriptions when they are long, someone has to fix that.']),
    ('D02', 'T-102', 'Blerim', ['We really need 2FA for the admin logins after that phishing attempt.',
                                'Admins are still logging in with just a password, we need a second factor.']),
    ('D03', 'T-103', 'Genc', ['Half of our reminder emails are ending up in people\'s spam folder.',
                              'Customers say they never got the payment reminders, they were in junk mail.']),
    ('D04', 'T-104', 'Blerim', ['The VAT changes in January, new invoices have to use the new rate.',
                                'Invoices created after New Year need the updated VAT percentage.']),
    ('D05', 'T-105', 'Drita', ['The invoices page takes ages for big clients, we should paginate it.',
                               'Loading the invoice list freezes for the accounting firms with thousands of invoices.']),
    ('D06', 'T-106', 'Arta', ['The settings screen is still only in English, it needs Albanian.',
                              'Users keep asking for the settings page in Shqip.']),
    ('D07', 'T-107', 'Genc', ['The backup job failed again last night and nobody got an alert.',
                              'We only found out by chance that the nightly backup broke, we need alerts on it.']),
    ('D08', 'T-108', 'Blerim', ['We should bump Django to the new LTS before support ends.',
                                'Our Django version is running out of security updates, time to upgrade.']),
    ('D09', 'T-109', 'Drita', ['Customers want to download their client list as an Excel or CSV file.',
                               'Can we let people export all their clients to a spreadsheet?']),
    ('D10', 'T-110', 'Blerim', ['People in Switzerland see due dates one day early, it is a timezone thing.',
                                'The due date shifts by a day for users abroad, we must store dates in UTC.']),
    ('D11', 'T-111', 'Genc', ['One integration hammered the API yesterday, we need throttling.',
                              'We should limit how many API requests a single client can make per minute.']),
    ('D12', 'T-112', 'Lena', ['New signups get lost, let\'s build that getting-started checklist.',
                              'New accounts need a simple checklist: logo, first client, first invoice.']),
    ('D13', 'T-113', 'Blerim', ['Recurring invoices crashed on the leap day test, that has to be fixed.',
                                'Monthly recurring invoices break on February 29th.']),
    ('D14', 'T-114', 'Blerim', ['Accountants want to see who edited an invoice and when.',
                                'We need a history of changes on each invoice for the auditors.']),
    ('D15', 'T-115', 'Drita', ['The invoice editor is unusable on phones, the table overflows.',
                               'On mobile you cannot edit an invoice, the layout breaks.']),
]

# (task id, title, owner, [first wording, second wording], comes up again later?)
NEW_TASKS = [
    ('N01', 'Add a duplicate invoice button', 'Drita', ['Users want a button to copy an existing invoice.', 'That "duplicate invoice" button, we still need it.'], True),
    ('N02', 'Write release notes for version 3.4', 'Arta', ['Someone has to write the release notes for 3.4.', 'The 3.4 release notes still need writing.'], True),
    ('N03', 'Staging database with anonymised data', 'Genc', ['We need a staging copy of the database with the personal data anonymised.', 'Staging still runs on fake data, we need an anonymised copy of production.'], True),
    ('N04', 'Fix broken link in password reset email', 'Blerim', ['The link in the password reset email goes to a 404.', 'Password reset emails still have the dead link.'], True),
    ('N05', 'Filter invoices by status', 'Drita', ['It would help to filter the invoice list by paid, unpaid and overdue.', 'Users asked again for a status filter on invoices.'], True),
    ('N06', 'Prepare demo for the Chamber of Commerce', 'Arta', ['We have the Chamber of Commerce presentation on the 20th, we need a demo ready.', 'The demo for the Chamber of Commerce is not ready yet.'], True),
    ('N07', 'E-invoice XML export for the tax administration', 'Blerim', ['ATK will require the XML e-invoice format, we need an export.', 'We still need the XML export that the tax administration asked for.'], True),
    ('N08', 'Monitor disk usage on production', 'Genc', ['The production disk hit 90 percent, we need monitoring on it.', 'Disk space on prod is creeping up again, set up an alert.'], True),
    ('N09', 'Redesign the empty dashboard state', 'Lena', ['The dashboard looks broken when an account has no data yet.', 'New users still see that empty, confusing dashboard.'], True),
    ('N10', 'Confirm before deleting a client', 'Drita', ['Someone deleted a client by accident, we need a confirmation dialog.', 'Deleting a client still has no "are you sure" step.'], True),
    ('N11', 'Investigate 502 errors after deploys', 'Genc', ['Every deploy gives us a minute of 502 errors.', 'We still get 502s right after each deploy.'], True),
    ('N12', 'Update privacy policy for the new email provider', 'Arta', ['We switched email provider, so the privacy policy has to list them.', 'The privacy policy still mentions the old email provider.'], True),
    ('N13', 'Allow file attachments on invoices', 'Blerim', ['Clients want to attach the contract PDF to an invoice.', None], False),
    ('N14', 'Keyboard shortcuts in the invoice editor', 'Drita', ['Power users want keyboard shortcuts in the editor, like tab to add a line.', None], False),
    ('N15', 'Icons for the new payment statuses', 'Lena', ['We need icons for partially paid and refunded.', None], False),
    ('N16', 'Load test the API before the January campaign', 'Genc', ['Before the January campaign we should load test the API.', None], False),
    ('N17', 'Show overdue total on the dashboard', 'Drita', ['Owners want to see the total overdue amount right on the dashboard.', None], False),
    ('N18', 'Webhook when an invoice is paid', 'Blerim', ['An accounting partner wants a webhook when an invoice gets paid.', None], False),
    ('N19', 'Interview accountants about the reports page', 'Lena', ['Let\'s talk to three accountants about what they need from reports.', None], False),
    ('N20', 'Delete unused S3 buckets', 'Genc', ['We are paying for old S3 buckets nobody uses.', None], False),
    ('N21', 'Fix rounding with three-decimal prices', 'Blerim', ['Totals are off by a cent when prices have three decimals.', None], False),
    ('N22', 'Translate onboarding emails to Serbian', 'Arta', ['The onboarding emails need a Serbian version for clients in the north.', None], False),
    ('N23', 'Add a "mark as sent" action', 'Drita', ['People print invoices and want to mark them as sent by hand.', None], False),
    ('N24', 'Rotate the database password', 'Genc', ['The database password has not been changed since launch, rotate it.', None], False),
    ('N25', 'Pricing page copy for the new plans', 'Arta', ['The pricing page needs new text for the Pro and Team plans.', None], False),
    ('N26', 'Default payment terms per client', 'Blerim', ['Each client should have their own default payment terms, like 15 or 30 days.', None], False),
    ('N27', 'Illustrations for the onboarding screens', 'Lena', ['The onboarding screens need a few illustrations.', None], False),
    ('N28', 'Speed up the CI pipeline', 'Genc', ['CI takes 25 minutes now, can we cut that down?', None], False),
    ('N29', 'Show VAT breakdown on the invoice preview', 'Drita', ['The preview should show VAT per rate, not just the total.', None], False),
    ('N30', 'Survey users about the mobile app', 'Arta', ['Let\'s send a short survey asking if people want a mobile app.', None], False),
]

# (task id, title, owner, first wording, later wording, the approver's reason for rejecting)
WONT_DO = [
    ('W1', 'Dark mode for the dashboard', 'Lena', 'Several users asked for a dark mode, let\'s make a ticket.',
     'Dark mode came up again from a customer, can we add it?', 'Decided: not this year, design system first.'),
    ('W2', 'Native iPhone app', 'Drita', 'We should build a native iPhone app, put it on the board.',
     'What about doing an iOS app after all? Let\'s add it.', 'Decided: the web app works on phones; no native apps.'),
    ('W3', 'QuickBooks integration', 'Blerim', 'A prospect wants a QuickBooks integration, ticket it.',
     'Another lead asked for QuickBooks sync, we should build it.', 'Decided: QuickBooks is barely used in Kosovo.'),
    ('W4', 'Accept crypto payments', 'Blerim', 'Someone suggested crypto payments, let\'s track that.',
     'Let\'s add bitcoin payments to the list.', 'Decided: legal risk, not doing crypto.'),
    ('W5', 'Rewrite the frontend in Svelte', 'Drita', 'Honestly we should rewrite the frontend in Svelte, make a ticket.',
     'I still think a Svelte rewrite would pay off, let\'s plan it.', 'Decided: no rewrite, fix the current app.'),
    ('W6', 'Live chat widget for support', 'Arta', 'We could add a live chat widget for support, ticket please.',
     'Can we finally add that support chat widget?', 'Decided: not enough people to answer chats.'),
]

COMMITS = ["I'll take that.", "On it, I'll do it this week.", "Leave it with me.", "Assign it to me.",
           "I can pick that up.", "Mine, I'll handle it.", "Okay, I'll own that one.", "Sure, I'll do it."]

DISTRACTORS = [
    ('Blerim', 'I shipped the CSV import fix yesterday, it is live.'),
    ('Genc', 'The SSL certificate was renewed on Monday, all good.'),
    ('Arta', 'Sales were up twelve percent last month, nice work everyone.'),
    ('Drita', 'Did anyone watch the match last night?'),
    ('Lena', 'The coffee machine is fixed, by the way.'),
    ('Arta', 'Maybe one day we should think about AI features, no rush.'),
    ('Genc', 'It would be nice if everything was just faster in general.'),
    ('Blerim', 'Does anyone know when the accountant is back from holiday?'),
    ('Arta', 'Okay, so we agree to keep the prices the same for now.'),
    ('Drita', 'The new font looks great on the landing page.'),
    ('Genc', 'Server costs went down after last month\'s cleanup.'),
    ('Lena', 'I finished the new logo variations, they are in Figma.'),
    ('Blerim', 'The Django tests are all green after my merge.'),
    ('Arta', 'Reminder: the office is closed on Friday for the holiday.'),
    ('Drita', 'I fixed the typo on the login page this morning.'),
    ('Genc', 'Uptime was 99.9 percent last month.'),
    ('Lena', 'People seemed to like the new onboarding colours in the test.'),
    ('Arta', 'Our biggest client renewed for another year.'),
    ('Blerim', 'I looked at the logs, yesterday\'s error was a one-off from the provider.'),
    ('Drita', 'Who is ordering lunch today?'),
]

PEOPLE = ['Arta', 'Blerim', 'Drita', 'Genc', 'Lena']
