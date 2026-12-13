"""ForældreIntra (SkoleIntra) – EKSPERIMENTEL: login med almindeligt brugernavn/adgangskode og læsning af beskeder.

Sikkerhed: kun GET, bortset fra skolens egen login- og SAML-formular. Intet sendes til andre adresser end https://<skole>.m.skoleintra.dk.
Vi sender aldrig et læst/ulæst-statuskald; om ForældreIntra selv markerer en besked som læst, når den hentes, er ikke afprøvet.
Kontaktbekræftelse udfyldes aldrig – forælderen gør det selv.
Siderne er beskrevet ud fra andre åbne projekters iagttagelser (ikke prøvet mod en rigtig skole af PHome Aula):
login + børn + /messages/conversations + loadmessagesforselectedconversation ses i to uafhængige projekter;
getmessageforthreadlessconversation kun i ét (derfor reserve).
"""
from __future__ import annotations

import asyncio
import json
import re
from html.parser import HTMLParser
from urllib.parse import quote, unquote, urljoin, urlparse

import aiohttp

_VAERT = re.compile(r"[a-z0-9][a-z0-9-]*\.m\.skoleintra\.dk")
_BARN = re.compile(r"^/parent/(\d+)/([^/?#]+)/index$", re.I)  # barnets forside – også den side, login lander på
_SAML = {"samlresponse", "samlrequest", "relaystate"}
TID = 30


class IntraFejl(Exception):
    kode = "intra_forbindelse"
    efter_kode = False  # True: fejlen kom, efter adgangskoden var sendt (gentages den, stoppes der – så kontoen ikke spærres)


class LoginFejl(IntraFejl):
    kode = "intra_login"  # afvist adgangskode: der prøves ikke igen (ellers kan kontoen blive spærret)


class KontaktFejl(IntraFejl):
    kode = "intra_kontakt"  # ForældreIntra vil have kontaktoplysninger bekræftet – det gør forælderen selv


def vaert(tekst: object) -> str | None:
    """'minskole', 'minskole.m.skoleintra.dk' eller hele adressen → 'minskole.m.skoleintra.dk' (andet afvises)."""
    t = re.sub(r"^https?://", "", str(tekst or "").strip().lower()).split("/")[0]
    t = t if "." in t else f"{t}.m.skoleintra.dk"
    return t if _VAERT.fullmatch(t) else None


class _Side(HTMLParser):
    """Det lidt, vi skal bruge fra en side: formularer (felter + skjulte værdier), links med tekst og beskedlistens JSON."""

    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=True)
        self.formularer: list[dict] = []
        self.links: list[list[str]] = []
        self.json: list[str] = []
        self._form = self._a = None
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = {k.lower(): v or "" for k, v in attrs}
        if tag == "form":
            self._form = {"action": a.get("action", ""), "felter": {}, "navne": set()}
            self.formularer.append(self._form)
        elif tag in ("input", "button", "select", "textarea") and self._form is not None and a.get("name"):
            self._form["navne"].add(a["name"])
            if tag == "input" and a.get("type", "text").lower() not in ("submit", "button", "image", "checkbox", "radio") or "checked" in a:
                self._form["felter"][a["name"]] = a.get("value", "")
        elif tag == "a" and a.get("href"):
            self._a = [a["href"], ""]
            self.links.append(self._a)
        self.json += [v for k, v in a.items() if "messageconversations" in k]

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._form = None
        elif tag == "a":
            self._a = None

    def handle_data(self, data: str) -> None:
        if self._a is not None:
            self._a[1] += data


def boern(html: str, url: str, skole: str) -> list[dict]:
    """Børnene på kontoen: links til /parent/<id>/<navn>/Index (og siden, login landede på)."""
    s = _Side(html)
    ud: dict[str, dict] = {}
    for href, tekst in [[url, ""]] + s.links:
        fuld = urlparse(urljoin(url, href))
        if fuld.hostname != skole or not (m := _BARN.match(fuld.path)):
            continue
        tekst = " ".join(tekst.split())
        navn = tekst if 1 < len(tekst) <= 40 and not any(c.isdigit() for c in tekst) else unquote(m[2]).replace("_", " ").replace("-", " ").strip()
        b = ud.setdefault(m[1], {"id": f"fi_{m[1]}", "navn": navn, "fornavn": navn.split()[0] if navn else m[2], "institution": skole.split(".")[0],
                                 "gruppe": "", "kilde": "intra", "sti": f"/parent/{m[1]}/{m[2]}"})
        if tekst and b["navn"] == unquote(m[2]):  # et rigtigt navn fra menuen slår navnet fra adressen
            b["navn"], b["fornavn"] = navn, navn.split()[0]
    return list(ud.values())


def samtaler(html: str) -> list[dict] | None:
    """Indbakkens samtaler (JSON i en data-attribut): [{id: seneste besked-id, traad, emne, afsender, ulaest}]. None: ukendt side."""
    for raw in _Side(html).json:
        try:
            liste = json.loads(raw).get("Conversations")
        except (ValueError, AttributeError):
            continue
        if isinstance(liste, list):
            return [{"id": str(k["LatestMessageId"]), "traad": str(k.get("ThreadId") or ""), "emne": str(k.get("Subject") or ""),
                     "afsender": str((k.get("ProfileImageViewModel") or {}).get("Name") or k.get("SenderName") or ""),
                     "ulaest": bool(k.get("IsUnread"))}
                    for k in liste if isinstance(k, dict) and k.get("LatestMessageId")]
    return None


class Klient:
    def __init__(self, session: aiohttp.ClientSession, skole: str, brugernavn: str, adgangskode: str) -> None:
        self.s, self.skole, self.bruger, self._kode = session, skole, brugernavn, adgangskode
        self.base = f"https://{skole}"
        self.logget_ind = self._sendt = False
        self.diag: dict = {}  # indholdsfrit til diagnostik: hvad vi så (antal, nøgler) – aldrig navne, tekst eller adresser

    async def _hent(self, url: str, data: dict | None = None) -> tuple[str, str]:
        p = urlparse(url)
        if p.scheme != "https" or p.hostname != self.skole:  # adgangskoden og alt andet sendes kun til skolens egen adresse
            raise IntraFejl("ukendt adresse")
        try:
            async with asyncio.timeout(TID):
                async with (self.s.post(url, data=data) if data is not None else self.s.get(url)) as r:
                    tekst = await r.text()
                    if r.status >= 400:
                        raise IntraFejl(f"HTTP {r.status}")
                    return tekst, str(r.url)
        except (aiohttp.ClientError, TimeoutError, UnicodeDecodeError) as e:
            raise IntraFejl(type(e).__name__) from e

    @staticmethod
    def _login_form(s: _Side) -> dict | None:
        return next((f for f in s.formularer if {"UserName", "Password"} <= f["navne"]), None)

    async def login(self) -> list[dict]:
        """Log ind og find børnene. LoginFejl: afvist adgangskode · KontaktFejl: bekræft kontaktoplysninger i ForældreIntra."""
        self.logget_ind = self._sendt = False
        try:
            return await self._login()
        except IntraFejl as e:
            e.efter_kode = type(e) is IntraFejl and self._sendt
            raise

    async def _login(self) -> list[dict]:
        sendt = False
        html, url = await self._hent(f"{self.base}/Account/IdpLogin")
        for _ in range(6):
            if urlparse(url).path.rstrip("/").lower().endswith("/confirmcontacts"):
                raise KontaktFejl("bekræft kontaktoplysninger")
            s = _Side(html)
            self.diag["login_formularer"] = len(s.formularer)
            if f := self._login_form(s):
                if sendt:  # formularen kom igen: brugernavn eller adgangskode afvist
                    raise LoginFejl("afvist")
                felter = f["felter"] | {"UserName": self.bruger, "Password": self._kode} | ({"RoleType": "Parent"} if "RoleType" in f["navne"] else {})
                self._sendt = sendt = True  # (sat før kaldet: også en fejl i selve kaldet tæller)
                html, url = await self._hent(urljoin(url, f["action"] or url), felter)
                continue
            if f := next((f for f in s.formularer if _SAML & {n.lower() for n in f["felter"]}), None):
                html, url = await self._hent(urljoin(url, f["action"] or url), f["felter"])
                continue
            if fundet := boern(html, url, self.skole):
                self.logget_ind = True
                self.diag["boern"] = len(fundet)
                return fundet
            break
        raise IntraFejl("login-siden blev ikke genkendt")

    async def _side(self, sti: str) -> str:
        """GET på skolens adresse; udløbet session → nyt login én gang."""
        for forsoeg in (1, 2):
            if not self.logget_ind:
                await self.login()
            html, _ = await self._hent(urljoin(self.base, sti))
            if self._login_form(_Side(html)) is None:
                return html
            self.logget_ind = False
        raise IntraFejl("sessionen kunne ikke fornys")

    async def samtaler(self, barn_sti: str) -> list[dict]:
        liste = samtaler(await self._side(f"{barn_sti}/messages/conversations"))
        if liste is None:
            self.diag["indbakke"] = "ukendt format"
            raise IntraFejl("indbakken havde et ukendt format")
        self.diag["samtaler"] = len(liste)
        return liste

    async def besked(self, barn_sti: str, samtale: dict) -> dict | None:
        """Den seneste besked i samtalen: {afsender, emne, tekst (HTML)}. Ingen statusændring (læst/ulæst) sendes."""
        mid = samtale["id"]
        sti = f"{barn_sti}/messages/conversations/" + (
            f"loadmessagesforselectedconversation?threadId={quote(samtale['traad'])}&takeFromRootMessageId={quote(mid)}&takeToMessageId=0&searchRequest="
            if samtale["traad"] else f"getmessageforthreadlessconversation?messageId={quote(mid)}")
        try:
            data = json.loads(await self._side(sti))
        except ValueError:
            self.diag["besked"] = "ikke JSON"
            return None
        if isinstance(data, dict) and "Id" not in data:  # pakket ind, fx {"Messages": [...]}
            data = next((v for v in data.values() if isinstance(v, list)), data)
        liste = [d for d in (data if isinstance(data, list) else [data]) if isinstance(d, dict)]
        self.diag["besked_noegler"] = sorted({k for d in liste for k in d})[:30]
        b = next((d for d in liste if str(d.get("Id")) == mid), liste[-1] if liste else None)
        if not b or not (b.get("BaseText") or b.get("Text")):
            self.diag["besked"] = "ukendt format"
            return None
        self.diag.pop("besked", None)
        return {"afsender": str(b.get("SenderName") or samtale["afsender"]), "emne": str(b.get("Subject") or samtale["emne"]),
                "tekst": str(b.get("BaseText") or b.get("Text") or "")}
