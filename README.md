# Last-Shout

[![PyPI - Version](https://img.shields.io/pypi/v/last-shout.svg)](https://pypi.org/project/last-shout/)
[![PyPI - Python](https://img.shields.io/pypi/pyversions/last-shout.svg)](https://pypi.org/project/last-shout/)
[![Pre-Commit](https://img.shields.io/badge/Pre--Commit-Enabled-informational?logo=pre-commit)](https://github.com/pre-commit/pre-commit)

A command line tool to post a user's top artist statistics from [ListenBrainz](https://listenbrainz.org) or
[Last.fm](https://www.last.fm) to Mastodon and/or Bluesky.

## Installation

Installing the latest version from Github:

```bash
pipx install last-shout
```

## Getting started

In order to use Last-Shout, you need a music statistics source (ListenBrainz or Last.fm) and at least one place to
post to (Mastodon or Bluesky).

### ListenBrainz

ListenBrainz statistics are public, so only your username is needed:

```bash
last-shout --listenbrainz-user YOUR_USERNAME --set-listenbrainz
```

Once a ListenBrainz username is saved it is used by default. Options given on the command line
(`--user`/`--last-access-key` or `--listenbrainz-user`) select their own source for that run; if options for both are
given, use `--source lastfm` or `--source listenbrainz` to choose, which always takes precedence. ListenBrainz returns
at most 100 artists, and its periods are calendar based: `7day` is the last full week, `1month` the last full month,
`3month` the last full quarter, `6month` the last half year, and `12month` the current year so far (in January, the
previous full year). ListenBrainz calculates statistics periodically, so a new account may have none yet.

### Last.fm

```bash
last-shout --user YOUR_USERNAME --last-access-key YOUR_API_KEY --set-lastfm
```

Last.fm periods are rolling, so `12month` covers the last 12 months and posts call it "Yearly". ListenBrainz `12month`
posts are labelled with the calendar year the statistics cover.

### Mastodon

Register the application, authorize your account, and save both credentials in a single step:

```bash
last-shout --set-mastodon
```

You can also pass your instance URL directly to skip the instance prompt:

```bash
last-shout --mastodon-instance https://mastodon.social --set-mastodon
```

`--create-mastodon-app` and `--create-mastodon-user` are deprecated aliases that now run the same
combined flow.

## Help

```bash
usage: last-shout [-h] [-u USERNAME] [--last-access-key KEY] [--set-lastfm] [--listenbrainz-user USERNAME]
                  [--set-listenbrainz] [-s SOURCE] [-n NUM] [-p PERIOD] [-t] [--toot] [--skeet]
                  [--set-mastodon] [--create-mastodon-app] [--create-mastodon-user] [--mastodon-instance URL]
                  [--bluesky-handle HANDLE] [--bluesky-password PASSWORD] [--set-bluesky] [--config-dir PATH]
                  [--dry-run] [-v] [--version]

A program to post Last.fm or ListenBrainz statistics to social media platforms.
Share your music listening habits on Twitter, Mastodon, and Bluesky.

options:
  -h, --help            show this help message and exit

Last.fm Configuration:
  -u USERNAME, --user USERNAME
                        Last.fm username (default: None)
  --last-access-key KEY
                        Last.fm API access key (default: None)
  --set-lastfm          Save Last.fm credentials to configuration file (default: False)

ListenBrainz Configuration:
  --listenbrainz-user USERNAME
                        ListenBrainz username (default: None)
  --set-listenbrainz    Save ListenBrainz credentials to configuration file (default: False)

Statistics Configuration:
  -s SOURCE, --source SOURCE
                        Where to get statistics from. Options: lastfm, listenbrainz. If omitted, the source whose
                        options are given is used, then ListenBrainz when configured, otherwise Last.fm (default:
                        None)
  -n NUM, --number NUM  Number of top artists to include (1-1000 for Last.fm, 1-100 for ListenBrainz) (default: 10)
  -p PERIOD, --period PERIOD
                        Time period for top artists. Options: overall, 7day, 1month, 3month, 6month, 12month (default:
                        7day)

Social Media Posting:
  -t, --tweet           Post music statistics to Twitter (deprecated) (default: False)
  --toot                Post music statistics to Mastodon (default: False)
  --skeet               Post music statistics to Bluesky (default: False)

Mastodon Configuration:
  --set-mastodon        Create and save Mastodon credentials to configuration file (default: False)
  --create-mastodon-app
                        Create and register a new Mastodon application (deprecated; use --set-mastodon) (default:
                        False)
  --create-mastodon-user
                        Generate Mastodon user access token (deprecated; use --set-mastodon) (default: False)
  --mastodon-instance URL
                        Mastodon instance URL (e.g., https://mastodon.social) (default: None)

Bluesky Configuration:
  --bluesky-handle HANDLE
                        Bluesky handle (e.g., user.bsky.social) (default: None)
  --bluesky-password PASSWORD
                        Bluesky password or app password (default: None)
  --set-bluesky         Save Bluesky credentials to configuration file (default: False)

General Options:
  --config-dir PATH     Custom configuration directory path (default: None)
  --dry-run             Show what would be posted without actually posting (default: False)
  -v, --verbose         Enable verbose logging output (default: False)
  --version             Show version number and exit

Examples:
  last-shout -u my_username --toot
  last-shout -n 5 -p 1month --skeet
  last-shout --set-lastfm
  last-shout --listenbrainz-user my_username --set-listenbrainz
  last-shout --mastodon-instance https://mastodon.social --set-mastodon
  last-shout --source listenbrainz --toot
```

## Set Systemd Timer

Once you've set your credentials in the application, most users will want it to run on regular intervals, and if you're
running a Linux distribution with systemd you can set-up a timer to do that.

Start by a systemd unit file for it in `~/.config/systemd/user/last-shout-weekly.service`

```text
[Unit]
Description=Run weekly Last-Shout
After=network.target

[Service]
Type=oneshot
WorkingDirectory=%h
ExecStart=%h/.local/bin/last-shout --toot --skeet

[Install]
WantedBy=default.target
```

Now let's create a time for it in `~/.config/systemd/user/last-shout-weekly.timer`:

```text
[Unit]
Description=Start the Systemd service last-shout-weekly.service every Friday at 11:30

[Timer]
OnCalendar=Fri 11:30
Persistent=true

[Install]
WantedBy=timers.target
```

Then run the following to enable it:

```bash
systemctl --user enable --now last-shout-weekly.timer
```

Then reload the user daemon:

```bash
systemctl --user daemon-reload
```

Now run the following to verify the timer is enabled by running:

```bash
systemctl --user list-timers
```

If everything is alright you should see output similar to this:

```bash
bpepple@faramir:~$ systemctl --user list-timers
NEXT                          LEFT LAST                              PASSED UNIT                         ACTIVATES                     
Tue 2025-01-28 16:53:50 EST    23h Mon 2025-01-27 16:53:50 EST 4min 21s ago systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service
Fri 2025-01-31 11:30:00 EST 3 days Fri 2025-01-24 11:30:06 EST            - last-shout-weekly.timer      last-shout-weekly.service
-                                - Mon 2025-01-27 16:50:50 EST     7min ago grub-boot-success.timer      grub-boot-success.service

3 timers listed.

```
Now run the following to make sure the user timer can run even if they aren't logged in when the timer is ran:
```
sudo loginctl enable-linger username
```
To verify that the setting has been applied, check for a file with the same name as the user in the /var/lib/systemd/linger directory.
