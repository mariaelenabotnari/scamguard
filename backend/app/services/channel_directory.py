"""Popular Telegram channels, used to suggest channels that post the same messages.

Most are Moldovan: news outlets, local news, politicians, public institutions and anonymous pages.
A few are large Russian and Ukrainian channels whose posts are often repeated in Moldova. Being on it says nothing about a channel. A note only records that a published report named
the channel, with a link so people can judge for themselves. Edit the list freely: handles that
stop working are skipped.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DirectoryChannel:
    handle: str
    category: str
    note: str | None = None
    source_url: str | None = None


_IJC = (
    "Named in a disinformation report by IJC (Independent Journalism Center), 2025",
    "https://cji.md/en/disinformation-narratives-on-telegram-in-the-pre-election-context-cases-of-tv-channels-and-websites-closed-by-the-authorities-2/",
)
_OM = (
    "Named in a disinformation report by OpenMinds, 2024",
    "https://www.openminds.ltd/reports/russian-electoral-interference-in-moldova-and-georgia-2024-mapping-telegram-disinformation-networks",
)
_DFR = (
    "Named in a disinformation report by DFRLab, 2025",
    "https://dfrlab.org/2025/03/06/telegram-network-moldova/",
)
_IN = (
    "Named in a disinformation report by InsightNews, 2025",
    "https://insightnews.media/how-kremlin-propaganda-is-engineering-moldovas-vote-study-of-key-narratives-targeting-2025-elections/",
)
_DFR24 = (
    "Named in a disinformation report by DFRLab, 2024",
    "https://dfrlab.org/2024/04/12/moldova-digital-crosshairs-pro-russian-telegram-channels/",
)
_SBU = (
    "Named by Ukraine's security service as run from Russia, reported by IMI, 2022",
    "https://imi.org.ua/en/news/sbu-named-telegram-channels-coordinated-by-russia-s-special-services-i44524",
)
_RFJ = (
    "Named in a US government notice about election interference",
    "https://rewardsforjustice.net/rewards/rybar/",
)
_EU = (
    "Its author is on the EU sanctions list for information manipulation, 2026",
    "https://kyivindependent.com/eu-sanctions-kremlin-troll-factory-hacker-group-in-new-push-against-russian-hybrid-activities-2/",
)

CHANNELS: tuple[DirectoryChannel, ...] = (
    # News
    DirectoryChannel("@unimedia_info", "News"),
    DirectoryChannel("@zdgmd", "News"),
    DirectoryChannel("@newsmakerlive", "News"),
    DirectoryChannel("@tv8md", "News"),
    DirectoryChannel("@agoramd", "News"),
    DirectoryChannel("@nordnewsmd", "News"),
    DirectoryChannel("@realitateamd", "News"),
    DirectoryChannel("@stirimd", "News"),
    DirectoryChannel("@noi_md", "News"),
    DirectoryChannel("@diezmd", "News"),
    DirectoryChannel("@zugomd", "News"),
    DirectoryChannel("@ipn_md", "News"),
    DirectoryChannel("@tvrmoldova", "News"),
    DirectoryChannel("@jurnal_tv", "News"),
    DirectoryChannel("@moldovalibera", "News"),
    DirectoryChannel("@ziarulnational", "News"),
    DirectoryChannel("@realmorarinews", "News"),
    DirectoryChannel("@newsmdv", "News"),
    DirectoryChannel("@rupor_md", "News"),
    DirectoryChannel("@vesti24md", "News"),
    DirectoryChannel("@onlinemd24", "News"),
    DirectoryChannel("@newsmd24", "News"),
    DirectoryChannel("@PointNews", "News"),
    DirectoryChannel("@Ungureanu112", "News"),
    DirectoryChannel("@protv_chisinau_official", "News"),
    DirectoryChannel("@enewsmd", "News", *_IJC),
    DirectoryChannel("@KpMoldova", "News", *_IJC),
    DirectoryChannel("@canal5ru", "News", *_IJC),
    DirectoryChannel("@vedomostimd", "News", *_IJC),
    DirectoryChannel("@primulinmd", "News", *_IJC),
    DirectoryChannel("@gagauznewsmd", "News", *_IJC),
    DirectoryChannel("@rusputnikmd_2", "News", *_IN),
    DirectoryChannel("@bloknotmd", "News"),
    DirectoryChannel("@moldova_acum", "News", *_OM),
    DirectoryChannel("@pravdamdcom", "News"),
    DirectoryChannel("@salutmd", "News", *_OM),
    # Local and regional
    DirectoryChannel("@balti_newsmd", "Local and regional"),
    DirectoryChannel("@pridnestrovec", "Local and regional", *_IN),
    DirectoryChannel("@Republic_Of_GaGauzia_MD", "Local and regional", *_IJC),
    DirectoryChannel("@e_tiraspol", "Local and regional", *_OM),
    DirectoryChannel("@tiraspolnewsru", "Local and regional"),
    DirectoryChannel("@chisinautriumf", "Local and regional", *_DFR),
    DirectoryChannel("@causeninfo", "Local and regional", *_DFR),
    DirectoryChannel("@lifeinleova", "Local and regional", *_DFR),
    DirectoryChannel("@md_polit", "Local and regional"),
    DirectoryChannel("@chisinau_info1", "Local and regional"),
    DirectoryChannel("@live_chisinau", "Local and regional"),
    DirectoryChannel("@gazetasp", "Local and regional"),
    DirectoryChannel("@pridnestrovie_segodnya", "Local and regional"),
    # Politicians
    DirectoryChannel("@igordodon", "Politicians"),
    DirectoryChannel("@Victoria_Furtuna", "Politicians"),
    DirectoryChannel("@tirdea", "Politicians"),
    DirectoryChannel("@dimoglonina", "Politicians"),
    DirectoryChannel("@ionceban", "Politicians"),
    # Official
    DirectoryChannel("@Politia_Republicii_Moldova", "Official"),
    DirectoryChannel("@PolitiaDeFrontieraRM", "Official"),
    DirectoryChannel("@Primaria_Chisinau", "Official"),
    # Commentary and anonymous
    DirectoryChannel("@wtfmoldova", "Commentary and anonymous"),
    DirectoryChannel("@md_krot", "Commentary and anonymous", *_IN),
    DirectoryChannel("@grajdaninmoldovi", "Commentary and anonymous"),
    DirectoryChannel("@balkancentre", "Commentary and anonymous", *_OM),
    DirectoryChannel("@smuglianka", "Commentary and anonymous", *_IN),
    DirectoryChannel("@mv6566", "Commentary and anonymous", *_OM),
    DirectoryChannel("@MonitoringMD", "Commentary and anonymous", *_IN),
    DirectoryChannel("@MoldovaPolitics", "Commentary and anonymous", *_IN),
    DirectoryChannel("@trech_kich", "Commentary and anonymous", *_OM),
    DirectoryChannel("@tricolorthednestr", "Commentary and anonymous"),
    DirectoryChannel("@np_inform", "Commentary and anonymous"),
    DirectoryChannel("@latebuimistru", "Commentary and anonymous"),
    DirectoryChannel("@megavata", "Commentary and anonymous"),
    DirectoryChannel("@liuboviputeatishna", "Commentary and anonymous"),
    # Added in December 2026, last because channels are downloaded in this order
    DirectoryChannel("@moldovatelegraph", "News"),
    DirectoryChannel("@aifmoldova", "News"),
    DirectoryChannel("@ultimaoramd", "News"),
    DirectoryChannel("@europaliberamd", "News"),
    DirectoryChannel("@Omniapres", "News"),
    DirectoryChannel("@vtememd", "Local and regional"),
    DirectoryChannel("@chsreal", "Local and regional"),
    DirectoryChannel("@kishinev24", "Local and regional"),
    DirectoryChannel("@tsvtiraspol", "Local and regional"),
    DirectoryChannel("@tv_pmr", "Local and regional"),
    DirectoryChannel("@most_dnestr", "Local and regional"),
    DirectoryChannel("@gagauziarun", "Local and regional"),
    DirectoryChannel("@GaGauZia_v_efire", "Local and regional"),
    DirectoryChannel("@vostalep", "Politicians"),
    DirectoryChannel("@astoianoglo", "Politicians"),
    DirectoryChannel("@insider_md", "Commentary and anonymous"),
    DirectoryChannel("@Fluieras", "Commentary and anonymous"),
    DirectoryChannel("@observatorul", "Commentary and anonymous"),
    DirectoryChannel("@podslushano_md", "Commentary and anonymous"),
    DirectoryChannel("@tokanamd", "Commentary and anonymous"),
    DirectoryChannel("@moldovaelections", "Commentary and anonymous"),
    DirectoryChannel("@romania_ru", "Commentary and anonymous"),
    DirectoryChannel("@md_news24", "Commentary and anonymous"),
    DirectoryChannel("@mr_buimistr", "Commentary and anonymous"),
    DirectoryChannel("@gabrielcalin", "Commentary and anonymous", *_OM),
    DirectoryChannel("@mdprotest", "Commentary and anonymous"),
    DirectoryChannel("@kotletipmr", "Commentary and anonymous"),
    DirectoryChannel("@pandorapmr", "Commentary and anonymous", *_DFR24),
    DirectoryChannel("@pravdagagauzia", "Local and regional", *_DFR24),
    DirectoryChannel("@novostipmrcom", "Local and regional"),
    DirectoryChannel("@mir24moldova", "News"),
    # Large channels from outside Moldova come after the Moldovan ones
    DirectoryChannel("@cis91", "Russian and Ukrainian"),
    DirectoryChannel("@sputniklive", "Russian and Ukrainian"),
    DirectoryChannel("@legitimniy", "Russian and Ukrainian", *_SBU),
    DirectoryChannel("@rezident_ua", "Russian and Ukrainian", *_SBU),
    DirectoryChannel("@spletnicca", "Russian and Ukrainian", *_SBU),
    DirectoryChannel("@rybar", "Russian and Ukrainian", *_RFJ),
    DirectoryChannel("@yurasumy", "Russian and Ukrainian", *_EU),
    DirectoryChannel("@asupersharij", "Russian and Ukrainian"),
    DirectoryChannel("@tsargradtv", "Russian and Ukrainian"),
    DirectoryChannel("@rt_russian", "Russian and Ukrainian"),
    DirectoryChannel("@solovievlive", "Russian and Ukrainian"),
)
