"""Email services that hand out addresses for a few minutes (Module 8 R2, SRS BR-28).

Fake reviewers use them to open many accounts, so sign-up refuses them. Hand-written list of
the best-known ones; add to it freely. It can't be complete: the limits on new accounts and
the trust score are what stop the rest.
"""
from __future__ import annotations

DOMAINS = frozenset("""
    10mail.org 10minutemail.com 10minutemail.net 1secmail.com 1secmail.net 1secmail.org
    20minutemail.com 33mail.com anonbox.net anonymbox.com burnermail.io byom.de crazymailing.com
    cuvox.de dayrep.com deadaddress.com despam.it discard.email discardmail.com
    disposablemail.com dispostable.com dropmail.me einrot.com emailfake.com emailondeck.com
    emailtemporanea.com emltmp.com fakeinbox.com fakemail.net fakemailgenerator.com fleckens.hu
    generator.email getairmail.com getnada.com grr.la guerrillamail.biz guerrillamail.com
    guerrillamail.de guerrillamail.info guerrillamail.net guerrillamail.org
    guerrillamailblock.com gustr.com harakirimail.com inboxbear.com inboxkitten.com
    incognitomail.com jetable.org jourrapide.com linshiyouxiang.net luxusmail.org mail-temp.com
    mail.tm mail7.io mailcatch.com maildrop.cc mailexpire.com mailforspam.com mailinator.com
    mailinator.net mailmetrash.com mailnesia.com mailnull.com mailpoof.com mailsac.com
    mailtemp.net mailto.plus minuteinbox.com mintemail.com moakt.com mohmal.com mvrht.com
    mytemp.email mytrashmail.com nada.email no-spam.ws nowmymail.com onetimeemail.net pokemail.net
    rhyta.com sharklasers.com shitmail.me smailpro.com spam4.me spambog.com spambox.us
    spamgourmet.com spamex.com superrito.com teleworm.us temp-mail.io temp-mail.org tempail.com
    tempinbox.com tempmail.com tempmail.dev tempmail.net tempmail.plus tempmailaddress.com
    tempmailo.com tempr.email throwawaymail.com tmail.ws tmpmail.net tmpmail.org trash-mail.com
    trashmail.com trashmail.de trashmail.net tutuapp.bid wegwerfmail.de yopmail.com yopmail.fr
    yopmail.net zetmail.com
""".split())


def is_throwaway(email: str) -> bool:
    """Whether an address is at one of `DOMAINS` or a subdomain of one."""
    parts = email.rsplit("@", 1)[-1].strip().lower().rstrip(".").split(".")
    return any(".".join(parts[i:]) in DOMAINS for i in range(len(parts) - 1))
