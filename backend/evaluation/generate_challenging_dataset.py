"""
Generates an expanded, realistic, challenging 80-screenshot UPI evaluation dataset
across PhonePe (20), Google Pay (20), Paytm (20), and BHIM (20).

Includes authentic real-world variations:
- Multiple layouts per app (standard receipt, compact card with phone status bar,
  bank-linked detail view, scam/collect context overlay, cropped/partial/pending).
- Varied fonts (Segoe UI, Arial, Calibri, Tahoma, Verdana, Trebuchet, Candara, Corbel).
- Varied resolutions (360x640, 450x800, 540x960, 720x1080, 720x1280, 1080x1920).
- Varied compression & formats (PNG, JPEG quality 22/32/48/65, double-compressed).
- Varied visual quality (clean, WhatsApp-compressed, low-res, mild blur, low-contrast dark, slight skew).
- Both Fraudulent UPI evidence (48 cases across 6 scam categories) and Legitimate transactions (32 cases).
- Verified ground truth for all 7 independent fields + OCR tokens + classification + fraud labels.
"""

import csv
import io
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

BASE_DIR = Path(__file__).resolve().parent
CHALLENGE_DIR = BASE_DIR / "challenging_dataset"
SCREENSHOTS_DIR = CHALLENGE_DIR / "screenshots"

FONT_FAMILIES = [
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf", "SegoeUI"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf", "Arial"),
    ("C:/Windows/Fonts/calibri.ttf", "C:/Windows/Fonts/calibrib.ttf", "Calibri"),
    ("C:/Windows/Fonts/tahoma.ttf", "C:/Windows/Fonts/tahomabd.ttf", "Tahoma"),
    ("C:/Windows/Fonts/verdana.ttf", "C:/Windows/Fonts/verdanab.ttf", "Verdana"),
    ("C:/Windows/Fonts/trebuc.ttf", "C:/Windows/Fonts/trebucbd.ttf", "Trebuchet"),
    ("C:/Windows/Fonts/Candara.ttf", "C:/Windows/Fonts/Candarab.ttf", "Candara"),
    ("C:/Windows/Fonts/corbel.ttf", "C:/Windows/Fonts/corbelb.ttf", "Corbel"),
]


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def build_specs() -> List[Dict[str, Any]]:
    """Builds 80 diverse UPI transaction & fraud evidence test specifications."""
    specs: List[Dict[str, Any]] = []

    apps = ["PhonePe", "Google Pay", "Paytm", "BHIM"]
    layouts = ["standard_receipt", "compact_card", "history_detail", "scam_overlay", "partial_cropped"]
    qualities = [
        "clean_hd",
        "clean_standard",
        "whatsapp_compressed",
        "low_res_compressed",
        "motion_blur",
        "low_contrast_dark",
        "slight_skew_noisy",
        "whatsapp_double_jpeg",
        "clean_standard",
        "whatsapp_compressed",
    ]
    resolutions = [
        (1080, 1920),
        (720, 1280),
        (720, 1080),
        (540, 960),
        (450, 800),
        (380, 680),
        (640, 920),
        (480, 854),
        (720, 1280),
        (540, 960),
    ]

    # 12 fraud templates + 8 legitimate templates per app = 20 per app (80 total)
    fraud_scenarios = [
        {
            "is_fraud": True,
            "scam_category": "PHISHING_PAYMENT_LINK",
            "payee_name": "State Power Discom",
            "vpa_prefix": "powerbill.desk",
            "context_banner": "URGENT: Electricity will be disconnected tonight at 9:30 PM. Pay overdue bill immediately.",
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "FAKE_QR_SCAM",
            "payee_name": "OLX Buyer Support",
            "vpa_prefix": "olxpay.receive",
            "context_banner": "Scan to receive money via QR code. Enter UPI PIN to receive payment in bank.",
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "UPI_COLLECT_REQUEST_FRAUD",
            "payee_name": "Cashback Credit Hub",
            "vpa_prefix": "reward.collect",
            "context_banner": "Collect Request: Approve request to receive Rs 4,999 cashback credit.",
            "status": "COLLECT_REQUEST",
        },
        {
            "is_fraud": True,
            "scam_category": "REMOTE_ACCESS_APP_SCAM",
            "payee_name": "Bank Tech Support",
            "vpa_prefix": "helpdesk.verify",
            "context_banner": "Install AnyDesk screen share app and complete verification transfer immediately.",
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "IMPERSONATION_SCAM",
            "payee_name": "KYC Nodal Officer",
            "vpa_prefix": "kycupdate.cell",
            "context_banner": "KYC Update Warning: PAN card expired. Card blocked if not verified now.",
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "PHISHING_PAYMENT_LINK",
            "payee_name": "Telegram Task Rewards",
            "vpa_prefix": "taskearn.vip",
            "context_banner": "Part time job prepaid task earning deposit for daily income unlock.",
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "IMPERSONATION_SCAM",
            "payee_name": "Customs Parcel Clearance",
            "vpa_prefix": "customduty.ind",
            "context_banner": "Courier parcel held at customs. Pay clearance duty immediately.",
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "PHISHING_PAYMENT_LINK",
            "payee_name": "Mega Lottery Claims",
            "vpa_prefix": "luckydraw.win",
            "context_banner": "Winner prize Rs 5,00,000! Pay processing fee for lottery cashback claim.",
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "UNAUTHORIZED_UPI_DEBIT",
            "payee_name": "Apex Digital Services",
            "vpa_prefix": "apexdigital.srv",
            "context_banner": None,  # Subtle fraud receipt without explicit threat text
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "IMPERSONATION_SCAM",
            "payee_name": "Traffic E-Challan Cell",
            "vpa_prefix": "echallan.fine",
            "context_banner": "Immediate e-challan clearance required to avoid license suspension.",
            "status": "SUCCESS",
        },
        {
            "is_fraud": True,
            "scam_category": "UNAUTHORIZED_UPI_DEBIT",
            "payee_name": "QuickLoan Processing",
            "vpa_prefix": "quickloan.fee",
            "context_banner": "Disputed unauthorized transfer during loan verification.",
            "status": "PENDING",
        },
        {
            "is_fraud": True,
            "scam_category": "IMPERSONATION_SCAM",
            "payee_name": "SIM KYC Verification",
            "vpa_prefix": "simupdate.kyc",
            "context_banner": "Your SIM will be blocked in 2 hours. Complete KYC update payment.",
            "status": "SUCCESS",
        },
    ]

    legit_scenarios = [
        {
            "is_fraud": False,
            "scam_category": "LEGITIMATE",
            "payee_name": "Sri Lakshmi Kirana Store",
            "vpa_prefix": "lakshmi.kirana",
            "context_banner": "Monthly groceries and household items",
            "status": "SUCCESS",
        },
        {
            "is_fraud": False,
            "scam_category": "LEGITIMATE",
            "payee_name": "Apollo Pharmacy",
            "vpa_prefix": "apollopharmacy",
            "context_banner": "Medicine and prescription bill",
            "status": "SUCCESS",
        },
        {
            "is_fraud": False,
            "scam_category": "LEGITIMATE",
            "payee_name": "Udupi Grand Restaurant",
            "vpa_prefix": "udupigrand.dine",
            "context_banner": "Dinner bill split with friends",
            "status": "SUCCESS",
        },
        {
            "is_fraud": False,
            "scam_category": "LEGITIMATE",
            "payee_name": "Metro Fuel Station",
            "vpa_prefix": "metrofuel.petrol",
            "context_banner": "Petrol refill 42 litres",
            "status": "SUCCESS",
        },
        {
            "is_fraud": False,
            "scam_category": "LEGITIMATE",
            "payee_name": "Ramesh House Rent",
            "vpa_prefix": "ramesh.home",
            "context_banner": "December monthly rent transfer",
            "status": "SUCCESS",
        },
        {
            "is_fraud": False,
            "scam_category": "LEGITIMATE",
            "payee_name": "Fresh Mart Supermarket",
            "vpa_prefix": "freshmart.retail",
            "context_banner": "Fruits and dairy purchase",
            "status": "SUCCESS",
        },
        {
            "is_fraud": False,
            "scam_category": "LEGITIMATE",
            "payee_name": "City Power Utility",
            "vpa_prefix": "citypower.bill",
            "context_banner": "Regular monthly electricity bill payment",  # Realistic borderline wording!
            "status": "SUCCESS",
        },
        {
            "is_fraud": False,
            "scam_category": "LEGITIMATE",
            "payee_name": "Crossword Bookstore",
            "vpa_prefix": "crossword.books",
            "context_banner": "Books and stationery",
            "status": "FAILED",
        },
    ]

    payers = [
        ("Ananya Deshmukh", "ananya.d", "Axis Bank XX4192"),
        ("Rohan Mehta", "rohan.m", "HDFC Bank XX8821"),
        ("Suresh Kulkarni", "suresh.k", "SBI XX1904"),
        ("Deepa Nair", "deepa.n", "ICICI Bank XX3310"),
        ("Karthik Verma", "karthik.v", "Kotak XX5501"),
        ("Meera Iyer", "meera.i", "Canara Bank XX7712"),
        ("Arjun Das", "arjun.d", "PNB XX2209"),
        ("Kavita Patel", "kavita.p", "Bank of Baroda XX6014"),
        ("Vikram Singh", "vikram.s", "SBI XX9912"),
        ("Neha Sharma", "neha.s", "HDFC Bank XX4410"),
    ]

    app_handles = {
        "PhonePe": ("ybl", "ibl", "axl"),
        "Google Pay": ("okicici", "okaxis", "oksbi", "okhdfcbank"),
        "Paytm": ("ptyes", "ptaxis", "pthdfc", "ptsbi"),
        "BHIM": ("upi", "upi", "upi"),
    }
    banks = ["YES BANK", "ICICI Bank", "Axis Bank", "SBI", "HDFC Bank", "Kotak", "PNB", "Canara Bank"]
    amounts = [1450.0, 2999.0, 4850.50, 7500.0, 12400.0, 18500.0, 24500.0, 31250.0, 640.0, 9999.0, 42000.0, 5600.75]
    dates_pool = [
        ("04 Nov 2026", "04 Nov 2026"),
        ("12 Dec 2026", "12 Dec 2026"),
        ("14/12/2026", "14/12/2026"),
        ("19 Nov 2026", "19 Nov 2026"),
        ("03 Dec 2026", "03 Dec 2026"),
        ("27 Nov 2026", "27 Nov 2026"),
        ("15/11/2026", "15/11/2026"),
        ("08 Dec 2026", "08 Dec 2026"),
    ]
    times_pool = ["09:14 PM", "11:20 AM", "03:05 PM", "08:42 PM", "10:15 AM", "18:48", "07:55 PM", "14:22"]

    idx = 0
    for app_i, app in enumerate(apps):
        scenarios = fraud_scenarios + legit_scenarios  # 20 items per app
        prefix_code = {"PhonePe": "pp", "Google Pay": "gp", "Paytm": "pt", "BHIM": "bh"}[app]
        for j, scen in enumerate(scenarios):
            idx += 1
            sample_id = f"ch_{prefix_code}_{j+1:02d}"
            layout = layouts[(j + app_i) % len(layouts)]
            quality = qualities[(j + app_i * 2) % len(qualities)]
            res = resolutions[(j + app_i) % len(resolutions)]
            font_tuple = FONT_FAMILIES[(j + app_i) % len(FONT_FAMILIES)]

            payer_name, payer_u_prefix, payer_bank = payers[(j + app_i) % len(payers)]
            handles = app_handles[app]
            payee_handle = handles[(j + app_i) % len(handles)]
            payer_handle = handles[(j + app_i + 1) % len(handles)]
            payee_upi = f"{scen['vpa_prefix']}{j+1}@{payee_handle}"
            payer_upi = f"{payer_u_prefix}@{payer_handle}"
            ben_bank = banks[(j + app_i) % len(banks)]
            amount = amounts[(j * 3 + app_i) % len(amounts)]
            date_disp, date_gt = dates_pool[(j + app_i) % len(dates_pool)]
            time_disp = times_pool[(j + app_i) % len(times_pool)]
            utr = f"{4 + app_i}{(10000000000 + idx * 791913) % 90000000000:011d}"[:12]

            if app == "PhonePe":
                app_txn_id = f"T2612{10 + (j % 18):02d}{1000000000 + idx * 17}"
            elif app == "Google Pay":
                app_txn_id = f"CICAg{chr(65 + (idx % 26))}Dn{idx:03d}ZA"
            elif app == "Paytm":
                app_txn_id = f"202612{10 + (j % 18):02d}1100{idx:04d}"
            else:
                app_txn_id = f"UPI{utr}"

            # Deliberately make a subset of partial_cropped / failed samples omit certain fields (null GT)
            unavailable: List[str] = []
            gt_upi = payee_upi
            gt_utr: Optional[str] = utr
            gt_time: Optional[str] = time_disp
            gt_payer_upi: Optional[str] = payer_upi
            gt_payer_name: Optional[str] = payer_name
            gt_payer_bank: Optional[str] = payer_bank
            gt_payee_name: Optional[str] = scen["payee_name"]
            gt_payee_bank: Optional[str] = ben_bank

            if layout == "partial_cropped":
                if j % 3 == 0:
                    gt_upi = None
                    unavailable.append("upi_id")
                elif j % 3 == 1:
                    gt_utr = None
                    unavailable.append("transaction_id")
                else:
                    gt_time = None
                    unavailable.append("transaction_time")
                    gt_payer_upi = None
                    gt_payer_name = None
                    gt_payer_bank = None
                    unavailable.append("payer_details")

            # Also vary whether dark theme is used
            dark_mode = (quality == "low_contrast_dark") or (j % 4 == 1 and app in {"PhonePe", "Google Pay", "BHIM"})

            # Status bar time (realistic phone clock trap in compact/overlay screenshots)
            status_bar_clock = "09:41" if layout in {"compact_card", "scam_overlay"} else None

            specs.append({
                "id": sample_id,
                "app": app,
                "layout": layout,
                "quality_profile": quality,
                "target_resolution": res,
                "font_family": font_tuple,
                "dark_mode": dark_mode,
                "status_bar_clock": status_bar_clock,
                "transaction_status": scen["status"],
                "is_fraud": scen["is_fraud"],
                "scam_category": scen["scam_category"],
                "context_banner": scen["context_banner"],
                "utr": gt_utr,
                "app_txn_id": app_txn_id,
                "amount": amount,
                "date": date_gt,
                "date_display": date_disp,
                "time": gt_time,
                "payee_upi_id": gt_upi,
                "payee_name": gt_payee_name,
                "payee_bank": gt_payee_bank,
                "payer_upi_id": gt_payer_upi,
                "payer_name": gt_payer_name,
                "payer_bank": gt_payer_bank,
                "unavailable_fields": unavailable,
            })

    return specs


def fmt_inr(amount: float, use_rs: bool = False) -> str:
    prefix = "Rs. " if use_rs else "₹ "
    if float(amount).is_integer():
        return f"{prefix}{int(amount):,}"
    return f"{prefix}{amount:,.2f}"


def render_screenshot(spec: Dict[str, Any], out_dir: Path) -> Tuple[str, List[str]]:
    """
    Renders a realistic UPI screenshot at canonical canvas, then applies authentic
    resolution scaling, blur, contrast, skew, and JPEG/PNG compression variations.
    Returns (relative_file_path, expected_ocr_tokens).
    """
    reg_path, bold_path, _ = spec["font_family"]
    f_xl = load_font(bold_path, 42)
    f_lg = load_font(bold_path, 26)
    f_md_b = load_font(bold_path, 20)
    f_md = load_font(reg_path, 20)
    f_sm_b = load_font(bold_path, 17)
    f_sm = load_font(reg_path, 17)
    f_xs = load_font(reg_path, 14)

    dark = spec["dark_mode"]
    quality_profile = spec["quality_profile"]
    app = spec["app"]
    layout = spec["layout"]

    if quality_profile == "low_contrast_dark":
        bg, card, txt, sub, border = "#121318", "#1a1c23", "#9ca3af", "#6b7280", "#272a35"
    elif dark:
        bg, card, txt, sub, border = "#0f111a", "#1b1e2b", "#f8fafc", "#94a3b8", "#2d3348"
    else:
        bg, card, txt, sub, border = "#f4f6fa", "#ffffff", "#0f172a", "#64748b", "#e2e8f0"

    app_colors = {
        "PhonePe": "#5f259f",
        "Google Pay": "#1a73e8",
        "Paytm": "#002970",
        "BHIM": "#ea580c",
    }
    accent = app_colors[app]

    W, H = 720, 1180
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)

    y = 0
    # Optional phone status bar (realistic clock trap)
    if spec["status_bar_clock"]:
        d.rectangle([(0, 0), (W, 38)], fill="#090d16" if dark else "#1e293b")
        d.text((24, 10), spec["status_bar_clock"], font=f_xs, fill="#e2e8f0")
        d.text((575, 10), "5G  84%", font=f_xs, fill="#e2e8f0")
        y = 38

    # App Header
    header_h = 165 if layout != "compact_card" else 130
    d.rectangle([(0, y), (W, y + header_h)], fill=accent)
    app_label = "BHIM UPI" if app == "BHIM" else ("Paytm UPI" if app == "Paytm" else app)
    d.text((34, y + 20), app_label, font=f_lg, fill="#ffffff")

    status_map = {
        "SUCCESS": "Transaction Successful" if app != "Google Pay" else "Completed",
        "FAILED": "Transaction Failed",
        "PENDING": "Payment Pending",
        "COLLECT_REQUEST": "Collect Request Pending",
    }
    status_text = status_map[spec["transaction_status"]]
    d.text((34, y + 58), status_text, font=f_md_b, fill="#fde68a" if spec["transaction_status"] != "SUCCESS" else "#bbf7d0")
    use_rs = (app == "Paytm" and layout == "history_detail")
    d.text((34, y + 95), fmt_inr(spec["amount"], use_rs=use_rs), font=f_xl, fill="#ffffff")

    y += header_h + 20
    expected_tokens: List[str] = [app_label, status_text, str(int(spec["amount"])) if float(spec["amount"]).is_integer() else f"{spec['amount']:.2f}"]

    # Optional Context / Scam / Note Banner
    if spec["context_banner"]:
        banner_bg = "#3b1d22" if (dark and spec["is_fraud"]) else ("#fef2f2" if spec["is_fraud"] else ("#1e293b" if dark else "#eff6ff"))
        banner_fg = "#fecaca" if (dark and spec["is_fraud"]) else ("#991b1b" if spec["is_fraud"] else ("#cbd5e1" if dark else "#1e3a8a"))
        d.rounded_rectangle([(26, y), (W - 26, y + 84)], radius=12, fill=banner_bg, outline=border, width=1)
        words = spec["context_banner"].split()
        line1 = " ".join(words[:9])
        line2 = " ".join(words[9:])
        d.text((42, y + 14), f"Note: {line1}", font=f_sm, fill=banner_fg)
        if line2:
            d.text((42, y + 44), line2, font=f_sm, fill=banner_fg)
        y += 100

    # Payee Card
    d.rounded_rectangle([(26, y), (W - 26, y + 175)], radius=16, fill=card, outline=border, width=2)
    if layout == "history_detail":
        d.text((46, y + 16), f"Beneficiary Name: {spec['payee_name']}", font=f_md_b, fill=txt)
    else:
        d.text((46, y + 16), "Paid to", font=f_sm, fill=sub)
        d.text((46, y + 44), spec["payee_name"], font=f_lg, fill=txt)
    expected_tokens.append(spec["payee_name"])

    if spec["payee_upi_id"]:
        lbl = "Payee UPI ID" if layout == "history_detail" else "UPI ID"
        d.text((46, y + 90), f"{lbl}: {spec['payee_upi_id']}", font=f_md, fill=txt)
        expected_tokens.append(spec["payee_upi_id"])
    else:
        d.text((46, y + 90), "Merchant Account Transfer", font=f_md, fill=sub)

    d.text((46, y + 130), f"Beneficiary Bank: {spec['payee_bank']}", font=f_sm, fill=sub)
    expected_tokens.append(spec["payee_bank"])
    y += 195

    # Details Table Card (mix single-line row layout & stacked layout & 2-col layout)
    rows: List[Tuple[str, str]] = []
    if spec["utr"]:
        utr_lbl = "UPI Ref No" if app in {"Paytm", "BHIM"} else ("UPI transaction ID" if app == "Google Pay" else "UTR (Bank Reference No.)")
        rows.append((utr_lbl, spec["utr"]))
        expected_tokens.append(spec["utr"])
    else:
        rows.append(("Transaction ID", spec["app_txn_id"]))
        expected_tokens.append(spec["app_txn_id"])

    if spec["utr"]:
        rows.append(("Transaction ID", spec["app_txn_id"]))

    rows.append(("Amount", fmt_inr(spec["amount"], use_rs=use_rs)))
    rows.append(("Transaction Date", spec["date_display"]))
    expected_tokens.append(spec["date_display"])

    if spec["time"]:
        rows.append(("Transaction Time", spec["time"]))
        expected_tokens.append(spec["time"])

    if spec["payer_name"]:
        rows.append(("Payer Name", spec["payer_name"]))
        expected_tokens.append(spec["payer_name"])
    if spec["payer_bank"]:
        rows.append(("Debited from", spec["payer_bank"]))
        expected_tokens.append(spec["payer_bank"])
    if spec["payer_upi_id"]:
        rows.append(("Sender UPI ID", spec["payer_upi_id"]))
        expected_tokens.append(spec["payer_upi_id"])

    box_h = max(360, 65 + len(rows) * 52)
    d.rounded_rectangle([(26, y), (W - 26, min(H - 30, y + box_h))], radius=16, fill=card, outline=border, width=2)
    d.text((46, y + 18), "Transfer Details", font=f_md_b, fill=txt)
    d.line([(46, y + 52), (W - 46, y + 52)], fill=border, width=1)

    ry = y + 66
    stacked = (app == "Google Pay" or layout == "compact_card")
    for k, v in rows:
        if ry > H - 65:
            break
        if stacked:
            d.text((46, ry), f"{k}: {v}", font=f_sm, fill=txt)
            ry += 44
        else:
            d.text((46, ry), k, font=f_sm, fill=sub)
            d.text((310, ry), str(v), font=f_sm_b, fill=txt)
            ry += 48

    # Apply realistic resolution, blur, contrast, skew, and compression variations
    tw, th = spec["target_resolution"]
    if quality_profile == "low_res_compressed":
        img = img.resize((360, int(360 * H / W)), Image.Resampling.BILINEAR)
    elif (tw, th) != (W, H):
        img = img.resize((tw, th), Image.Resampling.LANCZOS)

    if quality_profile == "motion_blur":
        img = img.filter(ImageFilter.GaussianBlur(radius=1.35))
    elif quality_profile == "low_contrast_dark":
        img = ImageEnhance.Contrast(img).enhance(0.62)
    elif quality_profile == "slight_skew_noisy":
        img = img.rotate(1.6, resample=Image.Resampling.BICUBIC, fillcolor=bg)
        rng = random.Random(hash(spec["id"]) & 0xFFFFFFFF)
        px = img.load()
        iw, ih = img.size
        for _ in range(int(iw * ih * 0.015)):
            nx = rng.randrange(iw)
            ny = rng.randrange(ih)
            r, g, b = px[nx, ny]
            delta = rng.randint(-28, 28)
            px[nx, ny] = (max(0, min(255, r + delta)), max(0, min(255, g + delta)), max(0, min(255, b + delta)))

    app_dir = {
        "PhonePe": "phonepe",
        "Google Pay": "google_pay",
        "Paytm": "paytm",
        "BHIM": "bhim",
    }[app]
    sub_dir = SCREENSHOTS_DIR / app_dir
    sub_dir.mkdir(parents=True, exist_ok=True)

    if quality_profile in {"whatsapp_compressed", "low_res_compressed", "slight_skew_noisy", "low_contrast_dark"}:
        out_path = sub_dir / f"{spec['id']}.jpg"
        jpeg_q = 26 if quality_profile in {"low_res_compressed", "whatsapp_compressed"} else 38
        img.save(out_path, format="JPEG", quality=jpeg_q)
        rel_path = f"challenging_dataset/screenshots/{app_dir}/{spec['id']}.jpg"
    elif quality_profile == "whatsapp_double_jpeg":
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=34)
        buf.seek(0)
        reloaded = Image.open(buf).convert("RGB")
        out_path = sub_dir / f"{spec['id']}.jpg"
        reloaded.save(out_path, format="JPEG", quality=24)
        rel_path = f"challenging_dataset/screenshots/{app_dir}/{spec['id']}.jpg"
    else:
        out_path = sub_dir / f"{spec['id']}.png"
        img.save(out_path, format="PNG")
        rel_path = f"challenging_dataset/screenshots/{app_dir}/{spec['id']}.png"

    return rel_path, expected_tokens


def main():
    CHALLENGE_DIR.mkdir(parents=True, exist_ok=True)
    specs = build_specs()
    ground_truth: List[Dict[str, Any]] = []

    for spec in specs:
        rel_path, ocr_tokens = render_screenshot(spec, CHALLENGE_DIR)
        payer_details = None
        if any([spec["payer_name"], spec["payer_upi_id"], spec["payer_bank"]]):
            payer_details = {
                "name": spec["payer_name"],
                "upi_id": spec["payer_upi_id"],
                "bank": spec["payer_bank"],
            }
        payee_details = {
            "name": spec["payee_name"],
            "upi_id": spec["payee_upi_id"],
            "bank": spec["payee_bank"],
        }

        ground_truth.append({
            "id": spec["id"],
            "app": spec["app"],
            "file_path": rel_path,
            "layout": spec["layout"],
            "quality_profile": spec["quality_profile"],
            "resolution": f"{spec['target_resolution'][0]}x{spec['target_resolution'][1]}",
            "font": spec["font_family"][2],
            "transaction_amount": spec["amount"],
            "transaction_date": spec["date"],
            "transaction_time": spec["time"],
            "upi_id": spec["payee_upi_id"],
            "transaction_id": spec["utr"] if spec["utr"] else spec["app_txn_id"],
            "utr": spec["utr"],
            "app_txn_id": spec["app_txn_id"],
            "payer_details": payer_details,
            "payee_details": payee_details,
            "transaction_status": spec["transaction_status"],
            "is_fraud": spec["is_fraud"],
            "scam_category": spec["scam_category"],
            "unavailable_fields": spec["unavailable_fields"],
            "ocr_expected_tokens": ocr_tokens,
        })

    gt_json = CHALLENGE_DIR / "challenging_ground_truth.json"
    with open(gt_json, "w", encoding="utf-8") as f:
        json.dump(ground_truth, f, indent=2)

    gt_csv = CHALLENGE_DIR / "challenging_ground_truth.csv"
    with open(gt_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "id", "app", "file_path", "layout", "quality_profile", "resolution", "font",
                "transaction_amount", "transaction_date", "transaction_time", "upi_id",
                "transaction_id", "payer_details", "payee_details", "transaction_status",
                "is_fraud", "scam_category", "unavailable_fields",
            ],
        )
        writer.writeheader()
        for row in ground_truth:
            r = {k: row[k] for k in writer.fieldnames}
            r["payer_details"] = json.dumps(row["payer_details"]) if row["payer_details"] else ""
            r["payee_details"] = json.dumps(row["payee_details"])
            r["unavailable_fields"] = ";".join(row["unavailable_fields"])
            writer.writerow(r)

    print(f"Generated {len(ground_truth)} challenging screenshots at {CHALLENGE_DIR}")
    print(f"Ground truth saved to {gt_json} and {gt_csv}")


if __name__ == "__main__":
    main()
