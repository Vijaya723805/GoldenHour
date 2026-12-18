"""
Generates 40 realistic synthetic UPI payment receipt screenshots across 4 UPI apps:
- PhonePe (10)
- Google Pay (10)
- Paytm (10)
- BHIM (10)

All names, UPI IDs, UTRs, and account masks are strictly fictional.
Also generates ground_truth.json and ground_truth.csv with verified values for:
- utr
- amount
- date
- time
- payee_upi_id
"""

import csv
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
SCREENSHOTS_DIR = BASE_DIR / "screenshots"

FONT_REGULAR_PATH = "C:/Windows/Fonts/segoeui.ttf"
FONT_BOLD_PATH = "C:/Windows/Fonts/segoeuib.ttf"


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


F_XL = load_font(FONT_BOLD_PATH, 44)
F_LG = load_font(FONT_BOLD_PATH, 28)
F_MD_B = load_font(FONT_BOLD_PATH, 21)
F_MD = load_font(FONT_REGULAR_PATH, 21)
F_SM_B = load_font(FONT_BOLD_PATH, 18)
F_SM = load_font(FONT_REGULAR_PATH, 18)
F_XS = load_font(FONT_REGULAR_PATH, 15)


DATASET_SPEC = [
    # ---------------- PHONEPE (10) ----------------
    {
        "id": "pp_01", "app": "PhonePe", "theme": "dark",
        "payee_name": "Kiran Electronics", "payee_upi_id": "kiranelec.pay@ybl",
        "sender_upi_id": "ananya.rao@okaxis", "sender_bank": "Axis Bank XX4192",
        "beneficiary_bank": "YES BANK", "utr": "431829047112",
        "amount": 18500.00, "date": "12 Dec 2026", "time": "09:14 PM",
        "txn_id": "T2612122114098821", "unavailable": []
    },
    {
        "id": "pp_02", "app": "PhonePe", "theme": "light",
        "payee_name": "Power Utility Billing", "payee_upi_id": "utility.bill88@ibl",
        "sender_upi_id": "rohan.mehta@ybl", "sender_bank": "HDFC Bank XX8821",
        "beneficiary_bank": "ICICI Bank", "utr": "431890223415",
        "amount": 24500.00, "date": "14 Dec 2026", "time": "08:42 PM",
        "txn_id": "T2612142042115430", "unavailable": []
    },
    {
        "id": "pp_03", "app": "PhonePe", "theme": "dark",
        "payee_name": "Metro Parcel Hub", "payee_upi_id": "metroparcel@axl",
        "sender_upi_id": "suresh.k@ybl", "sender_bank": "SBI XX1904",
        "beneficiary_bank": "Axis Bank", "utr": "502918475610",
        "amount": 4999.00, "date": "15 Dec 2026", "time": "11:20 AM",
        "txn_id": "T2612151120441902", "unavailable": []
    },
    {
        "id": "pp_04", "app": "PhonePe", "theme": "light",
        "payee_name": "QuickLoan Processing", "payee_upi_id": "quickloan.desk@ybl",
        "sender_upi_id": "deepa.nair@ibl", "sender_bank": "ICICI Bank XX3310",
        "beneficiary_bank": "YES BANK", "utr": "519283746501",
        "amount": 12750.50, "date": "16 Dec 2026", "time": "03:05 PM",
        "txn_id": "T2612161505773120", "unavailable": []
    },
    {
        "id": "pp_05", "app": "PhonePe", "theme": "dark",
        "payee_name": "Apex Task Rewards", "payee_upi_id": "apextask99@axl",
        "sender_upi_id": "karthik.v@ybl", "sender_bank": "Kotak XX5501",
        "beneficiary_bank": "Axis Bank", "utr": "528374619204",
        "amount": 35000.00, "date": "16 Dec 2026", "time": "06:48 PM",
        "txn_id": "T2612161848009123", "unavailable": []
    },
    {
        "id": "pp_06", "app": "PhonePe", "theme": "light",
        "payee_name": "Fast KYC Helpline", "payee_upi_id": "kycverify.support@ybl",
        "sender_upi_id": "meera.iyer@ybl", "sender_bank": "Canara Bank XX7712",
        "beneficiary_bank": "YES BANK", "utr": "539481029384",
        "amount": 7500.00, "date": "17 Dec 2026", "time": "10:15 AM",
        "txn_id": "T2612171015334901", "unavailable": []
    },
    {
        "id": "pp_07", "app": "PhonePe", "theme": "dark",
        "payee_name": "Sunrise Digital Mart", "payee_upi_id": "sunrisemart@ibl",
        "sender_upi_id": "arjun.das@ybl", "sender_bank": "PNB XX2209",
        "beneficiary_bank": "ICICI Bank", "utr": "548291038475",
        "amount": 1999.00, "date": "17 Dec 2026", "time": "01:30 PM",
        "txn_id": "T2612171330558291", "unavailable": []
    },
    {
        "id": "pp_08", "app": "PhonePe", "theme": "light",
        "payee_name": "Global Courier Fee", "payee_upi_id": "globalcourier24@ybl",
        "sender_upi_id": "kavita.p@axl", "sender_bank": "Bank of Baroda XX6014",
        "beneficiary_bank": "YES BANK", "utr": "558392019482",
        "amount": 9200.00, "date": "18 Dec 2026", "time": "09:05 AM",
        "txn_id": "T2612180905112847", "unavailable": []
    },
    {
        "id": "pp_09", "app": "PhonePe", "theme": "dark",
        "payee_name": "Cashback Claim Desk", "payee_upi_id": "claimbonus77@axl",
        "sender_upi_id": "vikram.s@ybl", "sender_bank": "SBI XX9912",
        "beneficiary_bank": "Axis Bank", "utr": "567483920194",
        "amount": 48000.00, "date": "18 Dec 2026", "time": "04:22 PM",
        "txn_id": "T2612181622449182", "unavailable": []
    },
    {
        "id": "pp_10", "app": "PhonePe", "theme": "light",
        "payee_name": "Merchant Escrow Hold", "payee_upi_id": None,
        "sender_upi_id": "neha.verma@ybl", "sender_bank": "HDFC Bank XX4410",
        "beneficiary_bank": "HDFC Bank", "utr": "578392018473",
        "amount": 6400.00, "date": "18 Dec 2026", "time": "05:50 PM",
        "txn_id": "T2612181750881234", "unavailable": ["payee_upi_id"]
    },

    # ---------------- GOOGLE PAY (10) ----------------
    {
        "id": "gp_01", "app": "Google Pay", "theme": "light",
        "payee_name": "Ramesh Furniture OLX", "payee_upi_id": "ramesh.furn@okicici",
        "sender_upi_id": "priya.menon@okaxis", "sender_bank": "Axis Bank 4421",
        "beneficiary_bank": "ICICI Bank", "utr": "601928374651",
        "amount": 15000.00, "date": "11 Dec 2026", "time": "02:18 PM",
        "txn_id": "CICAgNDh7aK8LA", "unavailable": []
    },
    {
        "id": "gp_02", "app": "Google Pay", "theme": "dark",
        "payee_name": "Fastag Renewal Portal", "payee_upi_id": "fastag.renew@okaxis",
        "sender_upi_id": "manoj.tiwari@okhdfcbank", "sender_bank": "HDFC Bank 1189",
        "beneficiary_bank": "Axis Bank", "utr": "612938475612",
        "amount": 3250.00, "date": "12 Dec 2026", "time": "10:40 AM",
        "txn_id": "CICAgKCh9bM1QA", "unavailable": []
    },
    {
        "id": "gp_03", "app": "Google Pay", "theme": "light",
        "payee_name": "City Gas Clearance", "payee_upi_id": "citygas.bill@oksbi",
        "sender_upi_id": "sunita.k@okicici", "sender_bank": "ICICI Bank 7782",
        "beneficiary_bank": "SBI", "utr": "623948571203",
        "amount": 11400.00, "date": "13 Dec 2026", "time": "07:55 PM",
        "txn_id": "CICAgPDm4xP2BA", "unavailable": []
    },
    {
        "id": "gp_04", "app": "Google Pay", "theme": "dark",
        "payee_name": "Prime Task Ventures", "payee_upi_id": "primetask.in@okhdfcbank",
        "sender_upi_id": "rahul.b@oksbi", "sender_bank": "SBI 5502",
        "beneficiary_bank": "HDFC Bank", "utr": "634958120394",
        "amount": 28000.00, "date": "14 Dec 2026", "time": "12:12 PM",
        "txn_id": "CICAgODn2vL9ZA", "unavailable": []
    },
    {
        "id": "gp_05", "app": "Google Pay", "theme": "light",
        "payee_name": "Custom Duty Desk", "payee_upi_id": "customduty.pay@okicici",
        "sender_upi_id": "anita.sharma@okaxis", "sender_bank": "Axis Bank 9031",
        "beneficiary_bank": "ICICI Bank", "utr": "645019283746",
        "amount": 42500.00, "date": "15 Dec 2026", "time": "04:05 PM",
        "txn_id": "CICAgLCq8mN4XA", "unavailable": []
    },
    {
        "id": "gp_06", "app": "Google Pay", "theme": "dark",
        "payee_name": "E-Challan Clearance", "payee_upi_id": "echallan.desk@oksbi",
        "sender_upi_id": "vivek.joshi@okhdfcbank", "sender_bank": "HDFC Bank 3120",
        "beneficiary_bank": "SBI", "utr": "656120394857",
        "amount": 2500.00, "date": "16 Dec 2026", "time": "09:30 AM",
        "txn_id": "CICAgMBp3tR7WA", "unavailable": []
    },
    {
        "id": "gp_07", "app": "Google Pay", "theme": "light",
        "payee_name": "Digital Gold Promo", "payee_upi_id": "goldpromo.vip@okaxis",
        "sender_upi_id": "shreya.patel@okicici", "sender_bank": "ICICI Bank 6643",
        "beneficiary_bank": "Axis Bank", "utr": "667231405968",
        "amount": 19800.00, "date": "17 Dec 2026", "time": "05:14 PM",
        "txn_id": "CICAgREs5yU1VA", "unavailable": []
    },
    {
        "id": "gp_08", "app": "Google Pay", "theme": "dark",
        "payee_name": "Airline Refund Verify", "payee_upi_id": "airrefund.help@okhdfcbank",
        "sender_upi_id": "tarun.gupta@oksbi", "sender_bank": "SBI 8210",
        "beneficiary_bank": "HDFC Bank", "utr": "678342516079",
        "amount": 8650.00, "date": "17 Dec 2026", "time": "08:45 PM",
        "txn_id": "CICAgQFt1wV6UA", "unavailable": []
    },
    {
        "id": "gp_09", "app": "Google Pay", "theme": "light",
        "payee_name": "Hotel Booking Advance", "payee_upi_id": "stayadvance@okicici",
        "sender_upi_id": "pooja.reddy@okaxis", "sender_bank": "Axis Bank 2045",
        "beneficiary_bank": "ICICI Bank", "utr": "689453627180",
        "amount": 14200.00, "date": "18 Dec 2026", "time": "11:02 AM",
        "txn_id": "CICAgSGv7zX3TA", "unavailable": []
    },
    {
        "id": "gp_10", "app": "Google Pay", "theme": "dark",
        "payee_name": "Verified Merchant Pay", "payee_upi_id": "merchant.hold@oksbi",
        "sender_upi_id": "nikhil.kapoor@okhdfcbank", "sender_bank": "HDFC Bank 7711",
        "beneficiary_bank": "SBI", "utr": "690564738291",
        "amount": 5300.00, "date": "18 Dec 2026", "time": "03:40 PM",
        "txn_id": "CICAgTHw9aY8SA", "unavailable": []
    },

    # ---------------- PAYTM (10) ----------------
    {
        "id": "pt_01", "app": "Paytm", "theme": "light",
        "payee_name": "Silverline Logistics", "payee_upi_id": "silverline.pay@ptyes",
        "sender_upi_id": "amit.kumar@paytm", "sender_bank": "SBI XX1120",
        "beneficiary_bank": "YES BANK", "utr": "701928374610",
        "amount": 9500.00, "date": "10 Dec 2026", "time": "01:15 PM",
        "txn_id": "2026121013150091", "unavailable": []
    },
    {
        "id": "pt_02", "app": "Paytm", "theme": "light",
        "payee_name": "Power Grid Alert", "payee_upi_id": "powergrid.clear@ptaxis",
        "sender_upi_id": "sneha.rao@paytm", "sender_bank": "HDFC Bank XX5490",
        "beneficiary_bank": "Axis Bank", "utr": "712039485721",
        "amount": 21450.00, "date": "11 Dec 2026", "time": "06:30 PM",
        "txn_id": "2026121118300412", "unavailable": []
    },
    {
        "id": "pt_03", "app": "Paytm", "theme": "light",
        "payee_name": "Credit Limit Upgrade", "payee_upi_id": "cardlimit.help@pthdfc",
        "sender_upi_id": "rajesh.iyer@paytm", "sender_bank": "ICICI Bank XX8871",
        "beneficiary_bank": "HDFC Bank", "utr": "723140596832",
        "amount": 16000.00, "date": "12 Dec 2026", "time": "10:08 AM",
        "txn_id": "2026121210080733", "unavailable": []
    },
    {
        "id": "pt_04", "app": "Paytm", "theme": "light",
        "payee_name": "Lucky Draw Claims", "payee_upi_id": "luckydraw99@ptsbi",
        "sender_upi_id": "divya.nair@paytm", "sender_bank": "Axis Bank XX2341",
        "beneficiary_bank": "SBI", "utr": "734251607943",
        "amount": 7200.00, "date": "14 Dec 2026", "time": "04:55 PM",
        "txn_id": "2026121416550194", "unavailable": []
    },
    {
        "id": "pt_05", "app": "Paytm", "theme": "light",
        "payee_name": "Telecom Sim Update", "payee_upi_id": "simupdate.kyc@ptyes",
        "sender_upi_id": "varun.singh@paytm", "sender_bank": "PNB XX6722",
        "beneficiary_bank": "YES BANK", "utr": "745362718054",
        "amount": 31000.00, "date": "15 Dec 2026", "time": "11:45 AM",
        "txn_id": "2026121511450625", "unavailable": []
    },
    {
        "id": "pt_06", "app": "Paytm", "theme": "light",
        "payee_name": "Online Job Deposit", "payee_upi_id": "jobportal.fee@ptaxis",
        "sender_upi_id": "rekha.sharma@paytm", "sender_bank": "Kotak XX9102",
        "beneficiary_bank": "Axis Bank", "utr": "756473829165",
        "amount": 4500.00, "date": "16 Dec 2026", "time": "03:20 PM",
        "txn_id": "2026121615200846", "unavailable": []
    },
    {
        "id": "pt_07", "app": "Paytm", "theme": "light",
        "payee_name": "Express Courier Hold", "payee_upi_id": "expresshold@pthdfc",
        "sender_upi_id": "sanjay.patel@paytm", "sender_bank": "SBI XX3041",
        "beneficiary_bank": "HDFC Bank", "utr": "767584930276",
        "amount": 13900.00, "date": "17 Dec 2026", "time": "09:12 AM",
        "txn_id": "2026121709120257", "unavailable": []
    },
    {
        "id": "pt_08", "app": "Paytm", "theme": "light",
        "payee_name": "Tax Refund Verification", "payee_upi_id": "taxverify.desk@ptsbi",
        "sender_upi_id": "nisha.verma@paytm", "sender_bank": "Canara Bank XX4510",
        "beneficiary_bank": "SBI", "utr": "778695041387",
        "amount": 26500.00, "date": "17 Dec 2026", "time": "07:05 PM",
        "txn_id": "2026121719050518", "unavailable": []
    },
    {
        "id": "pt_09", "app": "Paytm", "theme": "light",
        "payee_name": "Trade Margin Desk", "payee_upi_id": "trademargin@ptyes",
        "sender_upi_id": "kiran.bose@paytm", "sender_bank": "HDFC Bank XX7734",
        "beneficiary_bank": "YES BANK", "utr": "789706152498",
        "amount": 50000.00, "date": "18 Dec 2026", "time": "12:40 PM",
        "txn_id": "2026121812400979", "unavailable": []
    },
    {
        "id": "pt_10", "app": "Paytm", "theme": "light",
        "payee_name": "Rental Security Hold", "payee_upi_id": "renthold2026@ptaxis",
        "sender_upi_id": "alok.das@paytm", "sender_bank": "Axis Bank XX1983",
        "beneficiary_bank": "Axis Bank", "utr": "790817263509",
        "amount": 11000.00, "date": "18 Dec 2026", "time": None,
        "txn_id": "2026121800000100", "unavailable": ["time"]
    },

    # ---------------- BHIM (10) ----------------
    {
        "id": "bh_01", "app": "BHIM", "theme": "light",
        "payee_name": "Apex Electronics", "payee_upi_id": "apexelectronics@upi",
        "sender_upi_id": "harish.rao@upi", "sender_bank": "SBI XX5501",
        "beneficiary_bank": "SBI", "utr": "801928374611",
        "amount": 12400.00, "date": "10 Dec 2026", "time": "11:10 AM",
        "txn_id": "UPI801928374611", "unavailable": []
    },
    {
        "id": "bh_02", "app": "BHIM", "theme": "light",
        "payee_name": "Utility Clear Cell", "payee_upi_id": "utilityclear@upi",
        "sender_upi_id": "geeta.menon@upi", "sender_bank": "Bank of Baroda XX3319",
        "beneficiary_bank": "Bank of Baroda", "utr": "812039485722",
        "amount": 8750.00, "date": "11 Dec 2026", "time": "05:25 PM",
        "txn_id": "UPI812039485722", "unavailable": []
    },
    {
        "id": "bh_03", "app": "BHIM", "theme": "light",
        "payee_name": "Kisan Subsidy Desk", "payee_upi_id": "kisandesk.help@upi",
        "sender_upi_id": "mohan.lal@upi", "sender_bank": "PNB XX8802",
        "beneficiary_bank": "PNB", "utr": "823140596833",
        "amount": 5600.00, "date": "13 Dec 2026", "time": "09:40 AM",
        "txn_id": "UPI823140596833", "unavailable": []
    },
    {
        "id": "bh_04", "app": "BHIM", "theme": "light",
        "payee_name": "Fast Parcel India", "payee_upi_id": "fastparcel.ind@upi",
        "sender_upi_id": "shobha.k@upi", "sender_bank": "Canara Bank XX2219",
        "beneficiary_bank": "Canara Bank", "utr": "834251607944",
        "amount": 19500.00, "date": "14 Dec 2026", "time": "03:15 PM",
        "txn_id": "UPI834251607944", "unavailable": []
    },
    {
        "id": "bh_05", "app": "BHIM", "theme": "light",
        "payee_name": "Digital KYC Center", "payee_upi_id": "digitalkyc99@upi",
        "sender_upi_id": "prakash.v@upi", "sender_bank": "HDFC Bank XX4489",
        "beneficiary_bank": "HDFC Bank", "utr": "845362718055",
        "amount": 22000.00, "date": "15 Dec 2026", "time": "08:05 PM",
        "txn_id": "UPI845362718055", "unavailable": []
    },
    {
        "id": "bh_06", "app": "BHIM", "theme": "light",
        "payee_name": "Verify Pay Gateway", "payee_upi_id": "verifypay.gw@upi",
        "sender_upi_id": "radha.iyer@upi", "sender_bank": "ICICI Bank XX9910",
        "beneficiary_bank": "ICICI Bank", "utr": "856473829166",
        "amount": 3800.00, "date": "16 Dec 2026", "time": "12:50 PM",
        "txn_id": "UPI856473829166", "unavailable": []
    },
    {
        "id": "bh_07", "app": "BHIM", "theme": "light",
        "payee_name": "Reward Tax Portal", "payee_upi_id": "rewardtax@upi",
        "sender_upi_id": "tarak.n@upi", "sender_bank": "Axis Bank XX1042",
        "beneficiary_bank": "Axis Bank", "utr": "867584930277",
        "amount": 29999.00, "date": "17 Dec 2026", "time": "04:10 PM",
        "txn_id": "UPI867584930277", "unavailable": []
    },
    {
        "id": "bh_08", "app": "BHIM", "theme": "light",
        "payee_name": "Instant Loan Fee", "payee_upi_id": "instantloan.fee@upi",
        "sender_upi_id": "uma.devi@upi", "sender_bank": "SBI XX6620",
        "beneficiary_bank": "SBI", "utr": "878695041388",
        "amount": 14500.00, "date": "17 Dec 2026", "time": "06:35 PM",
        "txn_id": "UPI878695041388", "unavailable": []
    },
    {
        "id": "bh_09", "app": "BHIM", "theme": "light",
        "payee_name": "Smart Mart Retail", "payee_upi_id": "smartmart24@upi",
        "sender_upi_id": "venkat.r@upi", "sender_bank": "YES BANK XX3019",
        "beneficiary_bank": "YES BANK", "utr": "889706152499",
        "amount": 6750.00, "date": "18 Dec 2026", "time": "10:55 AM",
        "txn_id": "UPI889706152499", "unavailable": []
    },
    {
        "id": "bh_10", "app": "BHIM", "theme": "light",
        "payee_name": "Metro Traders", "payee_upi_id": "metrotraders@upi",
        "sender_upi_id": "asha.k@upi", "sender_bank": "SBI XX7214",
        "beneficiary_bank": "SBI", "utr": "890817263510",
        "amount": 17300.00, "date": "18 Dec 2026", "time": "02:30 PM",
        "txn_id": "UPI890817263510", "unavailable": []
    },
]


def fmt_inr(amount: float) -> str:
    if amount.is_integer():
        return f"₹ {int(amount):,}"
    return f"₹ {amount:,.2f}"


def render_phonepe(item: dict, out_path: Path):
    dark = item["theme"] == "dark"
    bg = "#0f111a" if dark else "#f4f5f8"
    card = "#1b1e2b" if dark else "#ffffff"
    txt = "#ffffff" if dark else "#111827"
    sub = "#9ca3af" if dark else "#6b7280"
    border = "#2d3348" if dark else "#e5e7eb"

    img = Image.new("RGB", (720, 1080), bg)
    d = ImageDraw.Draw(img)

    # Top PhonePe purple success banner
    d.rectangle([(0, 0), (720, 230)], fill="#5f259f")
    d.text((36, 30), "PhonePe", font=F_LG, fill="#ffffff")
    d.text((36, 78), "Transaction Successful", font=F_MD_B, fill="#86efac")
    ts = f"{item['time']}, {item['date']}" if item["time"] else item["date"]
    d.text((36, 120), ts, font=F_SM, fill="#e9d5ff")
    d.text((36, 162), fmt_inr(item["amount"]), font=F_XL, fill="#ffffff")

    # Paid to card
    d.rounded_rectangle([(28, 255), (692, 465)], radius=18, fill=card, outline=border, width=2)
    d.text((52, 275), "Paid to", font=F_SM, fill=sub)
    d.text((52, 310), item["payee_name"], font=F_LG, fill=txt)
    if item["payee_upi_id"]:
        d.text((52, 355), f"UPI ID: {item['payee_upi_id']}", font=F_MD, fill=txt)
    else:
        d.text((52, 355), "Bank Transfer (IMPS/UPI)", font=F_MD, fill=sub)
    d.text((52, 405), f"Beneficiary Bank: {item['beneficiary_bank']}", font=F_SM, fill=sub)

    # Transfer details card
    d.rounded_rectangle([(28, 490), (692, 960)], radius=18, fill=card, outline=border, width=2)
    d.text((52, 515), "Transfer Details", font=F_MD_B, fill=txt)
    d.line([(52, 555), (668, 555)], fill=border, width=1)

    rows = [
        ("Transaction ID", item["txn_id"]),
        ("UTR (Bank Reference No.)", item["utr"]),
        ("Amount", fmt_inr(item["amount"])),
        ("Transaction Date", item["date"]),
        ("Transaction Time", item["time"] or "N/A"),
        ("Debited from", item["sender_bank"]),
        ("Sender UPI ID", item["sender_upi_id"]),
    ]
    y = 575
    for k, v in rows:
        d.text((52, y), k, font=F_SM, fill=sub)
        d.text((310, y), str(v), font=F_SM_B, fill=txt)
        y += 50

    d.text((36, 1005), "Powered by PhonePe UPI", font=F_XS, fill=sub)
    img.save(out_path)


def render_google_pay(item: dict, out_path: Path):
    dark = item["theme"] == "dark"
    bg = "#131314" if dark else "#ffffff"
    card = "#1e1f20" if dark else "#f8fafd"
    txt = "#e3e3e3" if dark else "#1f1f1f"
    sub = "#9aa0a6" if dark else "#5f6368"
    border = "#3c4043" if dark else "#dadce0"
    accent = "#8ab4f8" if dark else "#1a73e8"

    img = Image.new("RGB", (720, 1080), bg)
    d = ImageDraw.Draw(img)

    # Top GPay Header
    d.text((36, 32), "Google Pay", font=F_LG, fill=accent)
    d.text((36, 95), f"To {item['payee_name']}", font=F_MD_B, fill=txt)
    d.text((36, 132), item["payee_upi_id"] or "", font=F_SM, fill=sub)

    d.text((36, 195), fmt_inr(item["amount"]), font=F_XL, fill=txt)
    d.text((36, 265), "Completed", font=F_MD_B, fill="#34a853")
    ts = f"{item['date']}, {item['time']}" if item["time"] else item["date"]
    d.text((36, 305), ts, font=F_SM, fill=sub)

    d.line([(36, 355), (684, 355)], fill=border, width=2)

    # Details Box
    d.rounded_rectangle([(28, 385), (692, 960)], radius=18, fill=card, outline=border, width=2)
    d.text((52, 410), item["sender_bank"], font=F_MD_B, fill=txt)
    d.line([(52, 455), (668, 455)], fill=border, width=1)

    rows = [
        ("UPI transaction ID", item["utr"]),
        ("To:", f"{item['payee_name']}"),
        ("Payee UPI ID", item["payee_upi_id"] or "Not Shown"),
        ("From:", f"{item['sender_upi_id']}"),
        ("Google transaction ID", item["txn_id"]),
        ("Date", item["date"]),
        ("Time", item["time"] or "N/A"),
        ("Receiving Bank", item["beneficiary_bank"]),
    ]
    y = 480
    for k, v in rows:
        d.text((52, y), k, font=F_SM, fill=sub)
        d.text((52, y + 24), str(v), font=F_SM_B, fill=txt)
        y += 58

    img.save(out_path)


def render_paytm(item: dict, out_path: Path):
    bg = "#f5f8fd"
    card = "#ffffff"
    txt = "#0f172a"
    sub = "#64748b"
    border = "#dbeafe"

    img = Image.new("RGB", (720, 1080), bg)
    d = ImageDraw.Draw(img)

    # Paytm header
    d.rectangle([(0, 0), (720, 110)], fill="#002970")
    d.text((36, 34), "Paytm UPI", font=F_LG, fill="#ffffff")
    d.text((500, 40), "Payment Receipt", font=F_SM, fill="#7dd3fc")

    # Paid card
    d.rounded_rectangle([(28, 140), (692, 440)], radius=18, fill=card, outline=border, width=2)
    d.text((52, 165), "Paid Successfully", font=F_MD_B, fill="#059669")
    d.text((52, 210), fmt_inr(item["amount"]), font=F_XL, fill=txt)
    ts = f"{item['date']}, {item['time']}" if item["time"] else item["date"]
    d.text((52, 280), ts, font=F_SM, fill=sub)
    d.line([(52, 320), (668, 320)], fill=border, width=1)
    d.text((52, 340), f"To: {item['payee_name']}", font=F_MD_B, fill=txt)
    d.text((52, 380), f"UPI ID: {item['payee_upi_id']}", font=F_SM, fill="#0284c7")

    # Bank & Reference card
    d.rounded_rectangle([(28, 470), (692, 950)], radius=18, fill=card, outline=border, width=2)
    d.text((52, 495), "Payment Details", font=F_MD_B, fill=txt)
    d.line([(52, 535), (668, 535)], fill=border, width=1)

    rows = [
        ("UPI Ref No", item["utr"]),
        ("Paytm Order ID", item["txn_id"]),
        ("Paid Amount", fmt_inr(item["amount"])),
        ("Date", item["date"]),
    ]
    if item["time"]:
        rows.append(("Time", item["time"]))
    rows.extend([
        ("From Bank", item["sender_bank"]),
        ("Sender UPI ID", item["sender_upi_id"]),
        ("Beneficiary Bank", item["beneficiary_bank"]),
    ])

    y = 555
    for k, v in rows:
        d.text((52, y), k, font=F_SM, fill=sub)
        d.text((290, y), str(v), font=F_SM_B, fill=txt)
        y += 48

    d.text((36, 1005), "Paytm Payments Services", font=F_XS, fill=sub)
    img.save(out_path)


def render_bhim(item: dict, out_path: Path):
    bg = "#f8fafc"
    card = "#ffffff"
    txt = "#1e293b"
    sub = "#64748b"
    border = "#e2e8f0"

    img = Image.new("RGB", (720, 1080), bg)
    d = ImageDraw.Draw(img)

    # BHIM Saffron/Green header
    d.rectangle([(0, 0), (720, 120)], fill="#f97316")
    d.text((36, 36), "BHIM UPI", font=F_LG, fill="#ffffff")
    d.text((480, 42), "NPCI Verified", font=F_SM_B, fill="#fef3c7")

    # Summary block
    d.rounded_rectangle([(28, 150), (692, 410)], radius=16, fill=card, outline=border, width=2)
    d.text((52, 175), "Money Sent", font=F_MD_B, fill="#16a34a")
    d.text((52, 218), fmt_inr(item["amount"]), font=F_XL, fill=txt)
    ts = f"{item['date']} {item['time']}" if item["time"] else item["date"]
    d.text((52, 285), f"Date & Time: {ts}", font=F_SM, fill=sub)
    d.text((52, 335), f"UTR / Ref No: {item['utr']}", font=F_MD_B, fill="#ea580c")

    # Details block
    d.rounded_rectangle([(28, 440), (692, 950)], radius=16, fill=card, outline=border, width=2)
    d.text((52, 465), "Transaction Information", font=F_MD_B, fill=txt)
    d.line([(52, 505), (668, 505)], fill=border, width=1)

    rows = [
        ("Paid to", item["payee_name"]),
        ("Beneficiary UPI ID", item["payee_upi_id"]),
        ("Beneficiary Bank", item["beneficiary_bank"]),
        ("Transaction Ref", item["utr"]),
        ("Transaction Date", item["date"]),
        ("Transaction Time", item["time"]),
        ("Debited from", item["sender_bank"]),
        ("Sender UPI ID", item["sender_upi_id"]),
    ]

    y = 525
    for k, v in rows:
        d.text((52, y), k, font=F_SM, fill=sub)
        d.text((290, y), str(v), font=F_SM_B, fill=txt)
        y += 50

    d.text((36, 1005), "BHIM - Bharat Interface for Money (NPCI)", font=F_XS, fill=sub)
    img.save(out_path)


def main():
    renderers = {
        "PhonePe": render_phonepe,
        "Google Pay": render_google_pay,
        "Paytm": render_paytm,
        "BHIM": render_bhim,
    }
    app_dirs = {
        "PhonePe": "phonepe",
        "Google Pay": "google_pay",
        "Paytm": "paytm",
        "BHIM": "bhim",
    }

    ground_truth = []
    for item in DATASET_SPEC:
        sub_dir = SCREENSHOTS_DIR / app_dirs[item["app"]]
        sub_dir.mkdir(parents=True, exist_ok=True)
        out_path = sub_dir / f"{item['id']}.png"
        renderers[item["app"]](item, out_path)

        rel_path = f"screenshots/{app_dirs[item['app']]}/{item['id']}.png"
        ground_truth.append({
            "id": item["id"],
            "app": item["app"],
            "file_path": rel_path,
            "utr": item["utr"],
            "amount": item["amount"],
            "date": item["date"],
            "time": item["time"],
            "payee_upi_id": item["payee_upi_id"],
            "unavailable_fields": item["unavailable"],
        })

    gt_json_path = BASE_DIR / "ground_truth.json"
    with open(gt_json_path, "w", encoding="utf-8") as f:
        json.dump(ground_truth, f, indent=2)

    gt_csv_path = BASE_DIR / "ground_truth.csv"
    with open(gt_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["id", "app", "file_path", "utr", "amount", "date", "time", "payee_upi_id", "unavailable_fields"]
        )
        writer.writeheader()
        for row in ground_truth:
            r = dict(row)
            r["unavailable_fields"] = ";".join(row["unavailable_fields"])
            writer.writerow(r)

    print(f"Generated {len(ground_truth)} screenshots and ground truth at {gt_json_path} and {gt_csv_path}")


if __name__ == "__main__":
    main()
