# Security

## Reporting a flaw

Please do not open an issue for a flaw that somebody could use against the owner
of a Meepearl: an issue is public. Report it in private instead, from the
[Security tab of this repository](https://github.com/jpreculeau/meepearl/security/advisories/new)
("Report a vulnerability"). Say which version it is, how Meepearl is installed,
and how to see the flaw.

Meepearl is made by one person in their free time. The aim is to answer within
two weeks and to say what comes of it, without commitment. Once it is fixed, the
flaw is told in an
[advisory](https://github.com/jpreculeau/meepearl/security/advisories) and in
[CHANGELOG.md](CHANGELOG.md), with your name if you wish.

## Which versions are fixed

The latest one, and no other: update to it. Mariner and Mariner 2, on which
Meepearl was built, are other projects.

## What is known and meant

Slicers give no password: the addresses that serve them (UVtools, SDCP) are open
to every device of the local network, which can send files, start and stop a
print through them. They are not answered from the Internet, and can be switched
off in the settings.
[Local network and Internet](https://jpreculeau.github.io/meepearl/internet.html)
says the rest.
