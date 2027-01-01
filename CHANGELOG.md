# VectorFall 0.1.1

## Check the birthday chart

Use the Simulate app, or run these commands after the server starts.

~~~sh
vf run forecast.birthday --max 10
vf run forecast.birthday --max 80
~~~

The first chart can end below 50%. The second usually crosses 50% at 23 people.
Each run uses 300,000 independent trials. For a maximum of 80, those trials give 23,700,000 group observations.
The API field paths now counts independent trials. Read the facts list for both counts.

## Check your setup

Run `vfctl doctor --quick`. It tells you if the optional SEC contact is set. It does not print the value.
If you use S&P 500 data, set VF_SEC_CONTACT in your local .env file to your name and email address.
Restart the container after a change. A remote service can still refuse the request.

The refresh checks the two Wikipedia tables and the SEC ticker list. It names the source on an HTTP failure.
The app checks each new raw file before it replaces the old file. A new market panel and its metadata
now go into one file. A failed write leaves the previous panel in place. A partial panel can still have gaps.
Check the coverage before you use the data. The full live S&P 500 refresh remains under review in issue #3.

## Upgrade

Back up your data directory and .env first. Use the 0.1.1 installer in the same installation folder.
This version reads the old panel and separate metadata. To go back to 0.1.0, restore your backup.
With the default settings, the GPU worker now starts with the server or on the first GPU job. An API import alone leaves it idle.

## Open work

The graph label and futures job fixes in PR #4 are still under review. They are outside this release.
