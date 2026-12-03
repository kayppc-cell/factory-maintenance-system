import base64
import datetime
from io import BytesIO
import json
import mimetypes
import os
import shutil
import time
import zipfile
import gc
import html
from zoneinfo import ZoneInfo
from urllib.parse import quote
import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client, Client

# --- 1. CONFIGURATION & SUPABASE SETUP ---
# กำหนด Base URL ของระบบ Streamlit App
DEFAULT_APP_URL = "https://factory-maintenance-system.streamlit.app"

BASE_FOLDER = (
    os.path.dirname(os.path.abspath(__file__))
    if "__file__" in locals()
    else os.getcwd()
)

# รองรับทั้ง st.secrets บน Streamlit Cloud และ Environment Variables
def get_secret(key_name, default=""):
    if key_name in st.secrets:
        return st.secrets[key_name]
    return os.getenv(key_name, default)

SUPABASE_URL = get_secret("SUPABASE_URL")
# Server-only key; never fall back to the public/publishable key.
SUPABASE_KEY = get_secret("SUPABASE_SECRET_KEY")
LINE_ACCESS_TOKEN = get_secret("LINE_ACCESS_TOKEN")
LINE_TARGET_ID = get_secret("LINE_TARGET_ID")
BOSS_PASSWORD = get_secret("BOSS_PASSWORD")
BIGBOSS_PASSWORD = get_secret("BIGBOSS_PASSWORD")

st.set_page_config(page_title="Smart Factory PM SYSTEM", page_icon="🔧", layout="wide")


# QR technician access remains unchanged; no app password gate.
if not str(SUPABASE_KEY).startswith("sb_secret_"):
    st.error("กรุณาตั้ง SUPABASE_SECRET_KEY เป็น Secret key ของโปรเจกต์นี้ใน Streamlit Secrets")
    st.stop()


@st.cache_resource
def init_supabase():
    try:
        if not SUPABASE_URL or not SUPABASE_KEY:
            return None
        return create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as e:
        print(f"Supabase init error: {type(e).__name__}")
        return None

supabase = init_supabase()

# Streamlit Cloud ใช้เวลา UTC เป็นค่าเริ่มต้น จึงต้องยึดเวลาไทยโดยตรง
# เพื่อไม่ให้รายการที่ส่งก่อน 07:00 น. ถูกบันทึกเป็นวันก่อนหน้า
THAILAND_TZ = ZoneInfo("Asia/Bangkok")

def thailand_now():
    return datetime.datetime.now(THAILAND_TZ)

def thailand_today():
    return thailand_now().date()

now = thailand_now()
current_time_str = now.strftime("%Y-%m-%d %H:%M:%S")

ADDITIONAL_ISSUE_ITEM_NO = -1
ADDITIONAL_ISSUE_LABEL = "รายงานปัญหาเพิ่มเติม (นอกเหนือจาก Checklist)"

MACHINES = {
    "CNC3X-01": "CNC 3 แกน #01", "CNC3X-02": "CNC 3 แกน #02",
    "CNC3X-03": "CNC 3 แกน #03", "CNC3X-04": "CNC 3 แกน #04",
    "CNC3X-05": "CNC 3 แกน #05", "CNC3X-06": "CNC 3 แกน #06",
    "CNC3X-07": "CNC 3 แกน #07", "CNC3X-08": "CNC 3 แกน #08",
    "CNC5X-01": "CNC 5 แกน #พิเศษ",
    "Crane no.1": "เครน CNC NO.1", "Crane no.2": "เครน QC NO.2",
    "QC-01": "เครื่องวัดความแข็ง",
    "QC-02": "เวอร์เนีย 1000 QC-VN-009", "QC-03": "เวอร์เนีย 300 QC-VN-011",
    "QC-04": "เวอร์เนีย 300 QC-VN-029", "QC-05": "เวอร์เนีย 200 QC-VN-025",
    "QC-06": "เวอร์เนีย 200 QC-VN-026", "QC-07": "เวอร์เนีย 200 QC-VN-027",
    "QC-08": "เวอร์เนีย 200 QC-VN-028", "QC-09": "เวอร์เนีย 600 QC-VN-010",
    "QC-10": "ไฮเกจ 300 QC-HG-006", "QC-11": "ไฮเกจ 600 QC-HG-007",
    "QC-12": "ไฮเกจ 1000 QC-HG-008", "QC-13": "ไมโคร 0-25 QC-MC-013",
    "QC-14": "ไมโคร 5-30 QC-MC-024", "QC-15": "CMM QC-CMM-001",
    "QC-16": "Laser QC-Laser-001", "QC-17": "เลื่อยสายพาน QC-SAW-001",
    "QC-18": "Faro Arm QC-AC-001", "QC-19": "Cimcore Arm 2.8 QC-AC-003",
    "QC-20": "Cimcore Arm 2.4 QC-AC-002", "QC-21": "Cimcore Arm 3.5 QC-AC-004",
    "COMP-01": "ปั๊มลม 1 COMP-01", "COMP-02": "ปั๊มลม 2 COMP-02",
    "GRINDING-01": "เครื่องเจียร GRINDING #01", "GRINDING-02": "เครื่องเจียร GRINDING #02",
    "CUTTER GRINDING-01": "เครื่องลับคม CUTTER GRINDING #01",
    "MILLING-01": "เครื่องมิลลิ่ง #01", "MILLING-02": "เครื่องมิลลิ่ง #02",
    "MILLING-03": "เครื่องมิลลิ่ง #03", "MILLING-04": "เครื่องเฟสเก็บขนาด",
    "LATHE-01": "เครื่องกลึง LATHE #01",
    "CUTTING-01": "เครื่องตัด CUTTING #01",
    "MIG CO2-01": "เครื่องเชื่อม MIG CO2 #01", "MIG CO2-02": "เครื่องเชื่อม MIG CO2 #02",
    "MIG CO2-03": "เครื่องเชื่อม MIG CO2 #03",
    "ARGON-01": "เครื่องเชื่อม ARGON #01", "ARGON-02": "เครื่องเชื่อม ARGON #02",
    "WELDING_ALUMINUM-01": "เครื่องเชื่อมอลูมิเนียม WELDING ALUMINUM #01",
    "BAND SAW-01": "เครื่องเลื่อยสายพาน #01", "BAND SAW-02": "เครื่องเลื่อยสายพาน #02",
    "BAND SAW-03": "เครื่องเลื่อยสายพาน #03",
    "FORKLIFT-01": "รถโฟคลิฟ FORKLIFT #01",
    "CAR-2ฒข-5050": "รถยนต์ทะเบียน 2ฒข-5050",
    "CAR-2ฒข-5353": "รถยนต์ทะเบียน 2ฒข-5353",
    "CAR-2ฒฆ-5151": "รถยนต์ทะเบียน 2ฒฆ-5151",
    "CAR-1ฒถ-5252": "รถยนต์ทะเบียน 1ฒถ-5252",
    "Truck-83-2329": "รถบรรทุกทะเบียน 83-2329",
}

CHECKLISTS = {
    "CNC": [
        "Worm up เครื่องจักร 15 นาที ทุกครั้งที่ใช้งาน", "เช็คระดับนำมัน Oil Matic Mesh ทุกวัน เติมเมื่อพร่อง",
        "ทำความสะอาด Air filter Mesh ทุกวัน", "ตรวจเช็คแรงดัน Air Control Unit ปกติเฉลี่ยที่ 0.5 Mpa",
        "เช็คน้ำมันชุด Gear ของ ATC ทุกวัน(เปลี่ยนถ่ายทุกปี)", "อัดจารบี Ballscrew และ Linear Guideทุก 1000 ชม.",
        "ตรวจสอบการเคลื่อนที่ของแกนทุกแกน (X,Y,Z)", "ตรวจสอบสภาพของน้ำ Coolant ถ่ายรูปค่าที่วัดได้ส่งเข้าระบบ",
        "การทำงานของ Coolant pump", "การทำงานของ Unclamp และการเปลี่ยน Tool", "การทำงานของ Spindle",
        "การทำงานของ Arm เปลี่ยน Tool", "ตรวจสอบระดับของน้ำ Coolant เติมเมื่ออยู่ระดับที่ต่ำ",
        "ความสะอาดทั่วไปของเครื่องจักรโดยรวม", "ตรวจสอบความพร้อมสภาพโดยรวม(ฟังด้วยหู ดูด้วยตา)", "ตรวจสอบสายไฮโดรลิกส์ และสายลม"
    ],
    "Crane no.1": [
        "ตรวจเช็คปุ่มกดต้องอยู่ในสภาพพร้อมใช้งาน ไม่แตก ไม่ชำรุด เสียหาย", "ตรวจเช็คการหยุดเครน เดินหน้า และถอยหลัง เมื่อปล่อยปุ่มกดต้องหยุดทันที",
        "ตรวจเช็คสลิงต้องไม่แตกฝอยเป็นหนาม\nและบิดงอ", "ตรวจเช็คตะขอต้องไม่มีรอยแตกร้าวสูญหายกิ๊ปปากตะขอไม่ชำรุดหรือหลุดหาย",
        "ตรวจเช็คสายบังคับเครนต้องไม่ชำรุดสายไฟไม่ขาดรุ่งริ่ง\nไม่เรียบร้อย", "ตรวจเช็คสัญญานเสียงเมื่อเริ่มเดินเครนต้องมีเสียงเตือนการทำงาน"
    ],
    "Crane no.2": [
        "ตรวจเช็คปุ่มกดต้องอยู่ในสภาพพร้อมใช้งาน ไม่แตก ไม่ชำรุด เสียหาย", "ตรวจเช็คการหยุดเครน เดินหน้า และถอยหลัง เมื่อปล่อยปุ่มกดต้องหยุดทันที",
        "ตรวจเช็คสลิงต้องไม่แตกฝอยเป็นหนาม\nและบิดงอ", "ตรวจเช็คตะขอต้องไม่มีรอยแตกร้าวสูญหายกิ๊ปปากตะขอไม่ชำรุดหรือหลุดหาย",
        "ตรวจเช็คสายบังคับเครนต้องไม่ชำรุดสายไฟไม่ขาดรุ่งริ่ง\nไม่เรียบร้อย", "ตรวจเช็คสัญญานเสียงเมื่อเริ่มเดินเครนต้องมีเสียงเตือนการทำงาน"
    ],
    "QC-01": ["ตรวจสอบความสะอาด", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบปุ่มกดต่างๆๆ", "ตรวจสอบอุปกรณ์การชาร์จ"],
    "QC-02": ["ตรวจดูสภาพของเวอร์เนียพร้อมใช้งานหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "ตรวจสอบที่คีบตรงปลายที่ใช้วัดชิ้นงาน เช็คว่ามีรอยบิ่น หรือสึกหล่อหรือไม่"],
    "QC-03": ["ตรวจดูสภาพของเวอร์เนียพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "ตรวจสอบที่คีบตรงปลายที่ใช้วัดชิ้นงาน เช็คว่ามีรอยบิ่น หรือสึกหล่อหรือไม่", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-04": ["ตรวจดูสภาพของเวอร์เนียพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "ตรวจสอบที่คีบตรงปลายที่ใช้วัดชิ้นงาน เช็คว่ามีรอยบิ่น หรือสึกหล่อหรือไม่", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-05": ["ตรวจดูสภาพของเวอร์เนียพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "ตรวจสอบที่คีบตรงปลายที่ใช้วัดชิ้นงาน เช็คว่ามีรอยบิ่น หรือสึกหล่อหรือไม่", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-06": ["ตรวจดูสภาพของเวอร์เนียพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "ตรวจสอบที่คีบตรงปลายที่ใช้วัดชิ้นงาน เช็คว่ามีรอยบิ่น หรือสึกหล่อหรือไม่", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-07": ["ตรวจดูสภาพของเวอร์เนียพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "ตรวจสอบที่คีบตรงปลายที่ใช้วัดชิ้นงาน เช็คว่ามีรอยบิ่น หรือสึกหล่อหรือไม่", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-08": ["ตรวจดูสภาพของเวอร์เนียพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "ตรวจสอบที่คีบตรงปลายที่ใช้วัดชิ้นงาน เช็คว่ามีรอยบิ่น หรือสึกหล่อหรือไม่", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-09": ["ตรวจดูสภาพของเวอร์เนียพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "ตรวจสอบที่คีบตรงปลายที่ใช้วัดชิ้นงาน เช็คว่ามีรอยบิ่น หรือสึกหล่อหรือไม่", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-10": ["ตรวจดูสภาพของไมโครพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-11": ["ตรวจดูสภาพของ Hight Gauge พร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-12": ["ตรวจดูสภาพของ Hight Gauge พร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการสไลด์ต้องไม่ติดขัด", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-13": ["ตรวจดูสภาพของไมโครพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการหมุนเข้าหมุนออกต้องไม่ติดขัด", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-14": ["ตรวจดูสภาพของไมโครพร้อมใช้งานหรือไม่", "ตรวจดู BATTERRY อ่อนหรือไม่", "ตรวจสอบการหมุนเข้าหมุนออกต้องไม่ติดขัด", "หลังเลิกงานต้องปิดสวิตส์ทุกครั้ง"],
    "QC-15": ["ตรวจดูสภาพของสายไฟ", "ตรวจดูสภาพของลมพร้อมใช้งานหรือไม่", "ตรวจดูสภาพของ SURFACE BASE", "ตรวจดูสภาพของ STICKER", "ตรวจสอบ COMPUTER", "ตรวจดูสภาพของหัว PROBE คตงอหรือไม่"],
    "QC-16": ["ตรวจดูสภาพของสายไฟ", "ตรวจดูสภาพ ของเครื่อง", "ตรวจดูสภาพของ Lend Laser", "ตรวจสอบ STICKER", "ตรวจสอบ COMPUTER"],
    "QC-17": ["ตรวจดูสภาพสายไฟ", "ตรวจดูสภาพของใบเลื่อย", "ตรวจดูสภาพของมอเตอร์", "ตรวจดูสภาพของสายพาน", "ตรวจสอบเครื่องเลื่อยสายพาน"],
    "QC-18": ["ตรวจดูสภาพของสายไฟ", "ตรวจดูสภาพ ARM ของเครื่อง", "ตรวจดูสภาพของหัว PROBE คตงอหรือไม่", "ตรวจสอบ STICKER", "ตรวจสอบ NOTEBOOK COMPUTER"],
    "QC-19": ["ตรวจดูสภาพของสายไฟ", "ตรวจดูสภาพ ARM ของเครื่อง", "ตรวจดูสภาพของหัว PROBE คตงอหรือไม่", "ตรวจสอบ STICKER", "ตรวจสอบ NOTEBOOK COMPUTER"],
    "QC-20": ["ตรวจดูสภาพของสายไฟ", "ตรวจดูสภาพ ARM ของเครื่อง", "ตรวจดูสภาพของหัว PROBE คตงอหรือไม่", "ตรวจสอบ STICKER", "ตรวจสอบ NOTEBOOK COMPUTER"],
    "QC-21": ["ตรวจดูสภาพของสายไฟ", "ตรวจดูสภาพ ARM ของเครื่อง", "ตรวจดูสภาพของหัว PROBE คตงอหรือไม่", "ตรวจสอบ STICKER", "ตรวจสอบ NOTEBOOK COMPUTER"],
    "COMP-01": ["เช็คแรงดัน (Pressure) ต้องไม่ต่ำกว่า 7 bar", "ตรวจสอบระดับน้ำมันไฮดรอลิก ต้องไม่ต่ำกว่าระดับต่ำสุด", "เช็คอุณหภูมิความร้อนต้องไม่เกิน 80 องศา", "เช็คการรั่วซีมของระบบน้ำมัน", "เช็คระบบเดรนน้ำ (Water Draen)"],
    "COMP-02": ["เช็คแรงดัน (Pressure) ต้องไม่ต่ำกว่า 7 bar", "ตรวจสอบระดับน้ำมันไฮดรอลิก ต้องไม่ต่ำกว่าระดับต่ำสุด", "เช็คอุณหภูมิความร้อนต้องไม่เกิน 80 องศา", "เช็คการรั่วซีมของระบบน้ำมัน", "เช็คระบบเดรนน้ำ (Water Draen)"],
    "GRINDING-01": ["การ Worm spindle และ TABLE SLIDE", "เช็คระดับนำมันไฮดรอลิก และ การทำงานของ PUMP", "เช็คระดับของน้ำยา COOLANNT PUMP", "ตรวจสอบการทำงานของแม่เหล็ก", "ตรวจสอบการทำงานของ SLIDE X,Y", "ตรวจสอบสภาพความพร้อมโดยรวมของเครื่องจักร", "ตรวจสอบระดับน้ำมันของ PUMPน้ำมันหล่อลื่น", "ตรวจสอบการทำงานของไฟฟ้าและแสงสว่าง"],
    "GRINDING-02": ["การ Worm spindle และ TABLE SLIDE", "ตรวจสอบการทำงานของแม่เหล็ก", "ตรวจสอบการทำงานของ SLIDE X,Y", "ตรวจสอบสภาพความพร้อมโดยรวมของเครื่องจักร", "ตรวจสอบระดับน้ำมันของ PUMPน้ำมันหล่อลื่น", "ตรวจสอบการทำงานของไฟฟ้าและแสงสว่าง", "ตรวจสอบการทำงานของตัวดูดอากศ"],
    "CUTTER GRINDING-01": ["การ WORM UP แกน Y พร้อมใช้งาน", "การ WORM UP แกน Z พร้อมใช้งาน", "ตรวจสอบการทำงานของไฟฟ้าและแสงสว่าง", "ตรวจสอบการทำงานของมอเตอร์ มีการหมุนปกติ", "ตรวจสอบการจับหัวคอเรต"],
    "MILLING": [
        "Worm Spindle ก่อนเริมงาน ตรวจสอบความ ผิดปกติของชุด  Back gauge  และ Motor", 
        "เช็ค Auto  Up-Down back gauge  และ Manual ( ความคร่องตัวในการเคลื่อนที่ของ Spindle )", 
        "ตรวจสอบการ SLIDE  ของแกน X", "ตรวจสอบการ SLIDE  ของแกน Y", "ตรวจสอบการ SLIDE  ของแกน Z", 
        "ระดับน้ำมันไฮดรอลิค ตรวจสอบน้ำมันในปั้มน้ำมันหล่อ ลื่นแกน  X,Y,Z", 
        "ตรวจสอบหน้าจอ  DIGITAL READ OUT และการทำ งานของ LINEAR SCALE", "หยอดน้ำมันหล่อลื่นทุกวันจันทร์", 
        "ตรวจสอบการทำงานของไฟฟ้าแสงสว่างของเครื่อง", "ตรวจสอบสภาพความพร้อมโดยรวมของเครื่องจักร  และอุกรณ์เสริมต่าง ๆ"
    ],
    "LATHE": [
        "Spindle ก่อนเริ่มงาน 15 นาที", "เช็คระดับน้ำมันเครื่องในห้องเกียร์", "เช็คระบบเฟื่องทดลองเปลี่ยนรอบตวามเร็วต่าง ๆ",
        "เช็ค AUTO แกน X,Y", "เช็คระดับน้ำมันหล่อลื่นใน PUMP", "เช็คน้ำมันหล่อเย็นและการทำงานของปั้ม",
        "ตรวจสอบหน้าจอ  DIGITAL  READ OUT และการ ทำงานของ  LINEAR  SCALE", "ตรวจเช็คสภาพและความตึงของสายพาน",
        "ตรวจสอบการทำงานของไฟฟ้าแสงสว่าง", "อัดจาระบีตามหัวอัดจาระบีทุก ๆ จุด", "ตรวจสอบความพร้อมสภาพโดยรวมของเครื่อง"
    ],
    "CUTTING": ["การ Worm spindle ก่อนเริ่มงาน เพื่อตรวจ ความผิดปกติของชุด Back gauge และ Motor", "เช็ค Auto Up-Down back gauge และ Manual ( ความคล่องตัวในการเคลื่อนที่ )", "ระดับน้ำมันไฮดรอลิค ตรวจสอบระดับในปั้มน้ำมัน หล่อลืนแกน  Back gauge", "ตรวจเช็ค  Switch  เปิด-ปิด", "ตรวจสอบ Digital  read out และการทำงาน ของ Linear  scale", "อัดจาระบีตามจุดที่อัดจาระบีทุกๆจุด", "ตรวจสอบใบมีด  บนและล่าง", "ตรวจสอบความพร้อมสภาพโดยรวมของเครื่อง จักรและอุปกรณ์เสริมต่าง ๆ"],
    "MIG CO2": ["ตรวจสภาพความพร้อมโดยรวมของเครื่อง", "เช็ค BREAKER เพื่อเช็คระบบไฟฟ้า ตามตำแหน่งไฟ โชว์ และสวิชท์ต่าง ๆ", "ตรวจสภาพความพร้อมของมาตราวัดแรงดัน ของก๊าซ CO2 และปรับตั้งอย่างถูกต้อง", "ตรวจจุดต่อของก๊าซ CO2 รั่วหรือไม่", "ตรวจสภาพความพร้อมของสายไฟ สายก๊าซ  CO2 ว่ารั่วหรือไม่", "ตรวจสภาพความพร้อมของสายกราวด์", "ทำความสะอาดหัวเชื่อมก่อนใช้งาน"],
    "ARGON": [
        "ตรวจสภาพความพรัอมโดยรวมของเครื่อง", "เช็ค  BREAKER  เพื่อเช็คระบบไฟฟ้า ตามตำแหน่งไฟ โชว์  และ SWITCH  ต่าง ๆ", 
        "ตรวจสภาพความพร้อมของมาตราวัดแรงดันของมาตรา วัดแรงดันของก๊าช  ARGON  และปรับตั้งอย่างถูกวิธี", "ตรวจุดต่อของสายก๊าช  ARGON  ก่อนว่ารั่วหรือไม่", 
        "ตรวจสภาพความพร้อมของสายกราว์", "ตรวจสภาพความพร้อมของสายไฟฟ้าสายก๊าช  ARGON และชุดหัวเชื่อม", 
        "ตรวจสภาพความพร้อมของ  SWITCH  หัวเชื่อม", "ทำความสะดาดชุดหัวเชื่อมก่อนใช้งาน"
    ],
    "WELDING_ALUMINUM": [
        "ตรวจสภาพความพรัอมโดยรวมของเครื่อง", "เช็ค  BREAKER  เพื่อเช็คระบบไฟฟ้า ตามตำแหน่งไฟ โชว์  และ SWITCH  ต่าง ๆ",
        "ตรวจสภาพความพร้อมของสายกราวด์ให้อยู๋ในสภาพ ความพร้อมอยู่เสมอ", "ตรวจจุดต่อของสายท่อแก๊สว่ารั่วหรือไม่",
        "เช็คระดับน้ำหล่อเย็นให้อยู่ในระดับพร้อมใช้งาน", "เช็คระดับแรงดันในถังแก๊สให้พร้อมใช้งาน",
        "ทำความสะอาดชุดหัวเชื่อมก่อนใช้งานอย่างสม่ำเสมอ"
    ],
    "BAND SAW": ["เช็ค Auto Up-Down Back Gauge และ Manual (ความคล่องตัวในการเคลื่อนที่ of Spindle)", "เช็คระดับน้ำมันไฮดรอลิค", "ตรวจน้ำมันหล่อลื่นเย็น ตรวจสอบการทำงานของปั๊ม COOLANT และสภาพของน้ำ COOLANT", "ตรวจสอบ Switch (สวิตซ์) หน้า BOX CONTROL", "ตรวจสอบระดับน้ำมันหล่อลื่นในห้องเกียร์"],
    "FORKLIFT": [
        "ตรวจเช็คระบบน้ำหม้อน้ำให้อยู่ในระดับ Hight", "ตรวจเช็คน้ำมันเครื่องยนต์ต้องอยู่ไม่เกินขีดที่3ของตัวเช็ค", "ตรวจเช็คไส้กรองและเป่าลมทำความสะอาด",
        "ตรวจเช็คการรั่วซึมofน้ำมันไฮดรอริก", "ตรวจเช็คระบบเบรคและน้ำมันเบรค", "ตรวจเช็คไฟส่องสว่างและไฟเลี้ยว",
        "ตรวจเช็คสัญญานแตร"
    ],
    "VEHICLE": [
        "เช็คยางรถยนต์ ไม่บวม หรือฉีกขาด",
        "เช็คหน้ากระจกรถ ต้องไม่มีรอยแตกร้าว",
        "เช็คระบบไฟหน้า ไฟเบรก ไฟเลี้ยว ไฟหรี่ และไฟฉุกเฉิน ต้องใช้ได้ทุกดวง",
        "เช็คที่ปัดน้ำฝน ต้องไม่แข็ง แห้ง หรือกรอบ",
        "เช็คเลขหน้าปัดไมล์ และถ่ายรูปเลขหน้าปัดไมล์ยืนยันก่อนเริ่มใช้งาน",
        "เช็คระดับน้ำมันเบรก ต้องอยู่ในระดับปกติ",
        "เช็คระดับน้ำมันเครื่อง ต้องอยู่ในระดับปกติ",
        "เช็คระดับหม้อพักน้ำ ต้องอยู่ในระดับปกติ",
        "เช็คระดับหม้อพักน้ำฉีดกระจก ต้องอยู่ในระดับปกติ",
        "เช็คระบบสายพานต่าง ๆ ต้องไม่เปื่อยหรือมีรอยฉีกขาด",
        "ตรวจสอบเอกสาร ประกัน / พ.ร.บ. / ภาษี",
        "ตรวจสอบแบตเตอรี่ น้ำกลั่น ขั้วแบต และการยึดแน่น หากมีช่องตาแมว ให้สีแสดงสถานะอยู่ในเกณฑ์ปกติ"
    ]
}

PHOTO_RULES = {
    "CNC": [2, 3, 4, 5, 8, 13], "Crane no.1": [3, 4], "Crane no.2": [3, 4], "QC-01": [4],
    "QC-02": [3], "QC-03": [2, 4], "QC-04": [2, 4], "QC-05": [2, 4], "QC-06": [2, 4],
    "QC-07": [2, 4], "QC-08": [2, 4], "QC-09": [2, 4], "QC-10": [2, 3], "QC-11": [2, 3], "QC-12": [2, 3],
    "QC-13": [2, 3], "QC-14": [2, 3], "QC-15": [6], "QC-16": [3], "QC-17": [2], "QC-18": [3], "QC-19": [3],
    "QC-20": [3], "QC-21": [3], "COMP-01": [1, 2, 3], "COMP-02": [1, 2, 3], "GRINDING-01": [2, 4, 7], "GRINDING-02": [2, 5],
    "CUTTER GRINDING-01": [], "MILLING": [6], "LATHE": [2, 5], "CUTTING": [3, 5, 7], "MIG CO2": [3, 4, 5],
    "ARGON": [3, 4, 6], "WELDING_ALUMINUM": [5, 6], "BAND SAW": [3, 5], "FORKLIFT": [1, 2, 5],
    "VEHICLE": list(range(1, 13))
}

def get_machine_type_by_id(machine_id):
    u_id = str(machine_id).upper().strip()
    if u_id.startswith("CAR-") or u_id.startswith("TRUCK-"): return "VEHICLE"
    elif "CUTTER" in u_id: return "CUTTER GRINDING-01"
    elif "MILLING" in u_id or "MILL" in u_id: return "MILLING"
    elif "CRANE NO.1" in u_id or "CRANE NO. 1" in u_id: return "Crane no.1"
    elif "CRANE NO.2" in u_id or "CRANE NO. 2" in u_id: return "Crane no.2"
    elif any(f"QC-{i:02d}" in u_id for i in range(1, 22)):
        for i in range(1, 22):
            if f"QC-{i:02d}" in u_id: return f"QC-{i:02d}"
    elif "COMP-01" in u_id: return "COMP-01"
    elif "COMP-02" in u_id: return "COMP-02"
    elif "GRINDING-01" in u_id: return "GRINDING-01"
    elif "GRINDING-02" in u_id: return "GRINDING-02"
    elif "LATHE" in u_id: return "LATHE"
    elif "CUTTING" in u_id: return "CUTTING"
    elif "MIG" in u_id: return "MIG CO2"
    elif "ARGON" in u_id: return "ARGON"
    elif "WELDING_ALUMINUM" in u_id: return "WELDING_ALUMINUM"
    elif "BAND" in u_id: return "BAND SAW"
    elif "FORKLIFT" in u_id: return "FORKLIFT"
    return "CNC"

def get_coordinates_by_machine(m_id, m_type):
    u_id = str(m_id).upper().strip()

    # แบบฟอร์มรถ: รายการตรวจแถว 6-17, ผู้ตรวจแถว 18, ผู้อนุมัติแถว 20, หมายเหตุ B23
    if m_type == "VEHICLE" or u_id.startswith("CAR-") or u_id.startswith("TRUCK-"):
        return 18, 20, "B23"
    
    # ⚡ 1. ล็อกเฉพาะ MILLING-04 (ช่างแถว 17, หัวหน้าแถว 19, บันทึกเพิ่มเติม B22)
    if "MILLING-04" in u_id or "MILLING NO. 4" in u_id or "MILLING NO.4" in u_id or "MILLING_04" in u_id:
        return 17, 19, "B22"

    # ⚡ 2. MILLING-01, 02, 03 (ช่างแถว 20, หัวหน้าแถว 22, บันทึกเพิ่มเติม B25)
    if "MILLING" in u_id or "MILL" in u_id or m_type == "MILLING": 
        return 20, 22, "B25"
        
    if "CUTTER" in u_id or m_type == "CUTTER GRINDING-01": return 13, 15, "B18"
    
    if any(k in u_id for k in ["QC-01", "QC-10", "QC-11", "QC-12", "QC-13", "QC-14"]): 
        return 10, 12, "B15"

    if any(k in u_id for k in ["QC-02", "QC-03", "QC-04", "QC-05", "QC-06", "QC-07", "QC-08", "QC-09", "QC-16", "QC-17", "QC-18", "QC-19", "QC-20", "QC-21"]): 
        return 11, 13, "B16"

    if "QC-15" in u_id: return 12, 14, "B17"
    if "ARGON-02" in u_id or "ARGON-01" in u_id: return 14, 16, "B19"
    if m_type == "FORKLIFT" or "FORKLIFT" in u_id: return 13, 15, "B18"
    if m_type == "CNC" or "CNC" in u_id: return 22, 24, "B28"
    if "CRANE" in u_id: return 14, 16, "B19"
    if "GRINDING" in m_type or "GRINDING" in u_id: return 16, 18, "B21"
    if m_type == "LATHE" or "LATHE" in u_id: return 17, 19, "B22"
    
    # ⚡ 3. CUTTING-01 (ช่างแถว 14, ผู้ตรวจสอบแถว 16, บันทึกเพิ่มเติม B19)
    if m_type == "CUTTING" or "CUTTING" in u_id: 
        return 14, 16, "B19"
        
    if m_type == "WELDING_ALUMINUM" or "WELDING_ALUMINUM" in u_id: return 13, 15, "B18"
    if m_type == "MIG CO2" or "MIG" in u_id: return 13, 15, "B18"
    if m_type == "BAND SAW" or "BAND" in u_id: return 11, 13, "B16"
    return 11, 13, "B16"

def set_cell_value_safe(ws, coordinate_str, value, alignment=None):
    try:
        cell = ws[coordinate_str]
        cell.value = value
        if alignment: cell.alignment = alignment
    except Exception as e:
        print(f"Cell write error at {coordinate_str}: {e}")

# --- 2. REALTIME SUPABASE ENGINE WITH PAGINATION ---
def database_error_hint(error):
    """Return a short diagnostic without printing credentials or request headers."""
    code = str(getattr(error, "code", "") or "").strip()
    raw = str(error).lower()
    if code == "23505" or "duplicate key" in raw:
        return "ข้อมูลซ้ำ (23505): ฐานข้อมูลไม่รับรายการตรวจที่มีอยู่แล้ว"
    if code == "42501" or "row-level security" in raw or "permission denied" in raw:
        return "สิทธิ์ฐานข้อมูล/RLS ปฏิเสธการบันทึก (42501)"
    if code == "23503":
        return "ข้อมูลอ้างอิงในฐานข้อมูลไม่ครบ (23503)"
    if "disk quota" in raw or "quota" in raw or "exceed" in raw:
        return "โควตาหรือพื้นที่ของ Supabase อาจเต็ม กรุณาดู Usage และ Logs ของโปรเจกต์"
    if "timeout" in raw or "connection" in raw or "network" in raw:
        return "การเชื่อมต่อฐานข้อมูลขัดข้อง กรุณาตรวจสอบสถานะ Supabase"
    return f"ฐานข้อมูลปฏิเสธคำขอ (รหัส {code})" if code else "ฐานข้อมูลปฏิเสธคำขอ กรุณาดู Streamlit Logs"

def save_log_to_supabase_bulk(list_of_logs):
    if not supabase or not list_of_logs:
        st.session_state["last_save_error"] = "ยังไม่ได้เชื่อมต่อ Supabase หรือไม่มีรายการให้บันทึก"
        return False
    try:
        # อัปเดตแถวเดิมตาม id แทน insert ซ้ำก่อนลบ ซึ่งชน unique constraint
        # หากไม่มีข้อมูลของวันนี้ ค่อย insert เป็นชุดเดียว
        contexts = {(str(log["machine_id"]), str(log["year_month"]),
                     int(log["day_num"]), str(log["role"])) for log in list_of_logs}
        old_by_context = {}
        for machine_id, year_month, day_num, role in contexts:
            old = supabase.table("maintenance_logs").select("id,item_no")\
                .eq("machine_id", machine_id)\
                .eq("year_month", year_month)\
                .eq("day_num", day_num)\
                .eq("role", role)\
                .execute()
            old_by_context[(machine_id, year_month, day_num, role)] = old.data or []

        pending_inserts = []
        for log in list_of_logs:
            context = (str(log["machine_id"]), str(log["year_month"]),
                       int(log["day_num"]), str(log["role"]))
            existing = next((row for row in old_by_context[context]
                             if int(row["item_no"]) == int(log["item_no"])), None)
            if existing:
                updated = supabase.table("maintenance_logs")\
                    .update(log).eq("id", existing["id"]).select("id").execute()
                if not updated.data:
                    raise RuntimeError("ไม่มีสิทธิ์แก้ไขรายการเดิมหรือรายการถูกลบระหว่างบันทึก")
            else:
                pending_inserts.append(log)
        if pending_inserts:
            inserted = supabase.table("maintenance_logs").insert(pending_inserts).execute()
            if len(inserted.data or []) != len(pending_inserts):
                raise RuntimeError("ฐานข้อมูลไม่ยืนยันการบันทึกรายการใหม่ครบทุกข้อ")

        # ไม่ลบแถวประวัติอัตโนมัติ; ถ้ามีข้อมูลเก่าซ้ำให้ตรวจแยกก่อน
        st.cache_data.clear()
        st.session_state.pop("last_save_error", None)
        return True
    except Exception as e:
        print(f"Supabase Safe Replace Error: {e}")
        st.session_state["last_save_error"] = database_error_hint(e)
        return False

LOG_COLUMNS = "id,timestamp,machine_id,day_num,year_month,tech_name,item_no,checklist_item,status,note,role"

def logs_to_dataframe(rows):
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).rename(columns={
        "timestamp": "Timestamp", "machine_id": "Machine_ID",
        "day_num": "Day_Num", "year_month": "Year_Month",
        "tech_name": "Tech_Name", "item_no": "Item_No",
        "checklist_item": "Checklist_Item", "status": "Status",
        "note": "Note", "role": "Role"
    })
    if "Day_Num" in df.columns:
        df["Day_Num"] = pd.to_numeric(df["Day_Num"], errors="coerce").fillna(0).astype(int)
    return df

@st.cache_data(ttl=30, show_spinner=False)
def fetch_day_logs(year_month, day_num):
    if not supabase: return pd.DataFrame()
    try:
        all_data = []
        page_size = 1000
        start = 0
        while True:
            res = supabase.table("maintenance_logs").select(LOG_COLUMNS)\
                .eq("year_month", year_month)\
                .eq("day_num", int(day_num))\
                .order("id")\
                .range(start, start + page_size - 1)\
                .execute()
            if not res.data:
                break
            all_data.extend(res.data)
            if len(res.data) < page_size:
                break
            start += page_size
            
        return logs_to_dataframe(all_data)
    except Exception as e:
        print(f"Supabase Fetch Day Error: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=60, show_spinner=False)
def fetch_month_logs(year_month, strict=False):
    if not supabase:
        if strict:
            raise RuntimeError("ไม่สามารถเชื่อมต่อ Supabase เพื่อสร้างไฟล์ Excel")
        return pd.DataFrame()
    try:
        all_data = []
        page_size = 1000
        start = 0
        while True:
            res = supabase.table("maintenance_logs").select(LOG_COLUMNS)\
                .eq("year_month", year_month)\
                .order("id")\
                .range(start, start + page_size - 1)\
                .execute()
            if not res.data:
                break
            all_data.extend(res.data)
            if len(res.data) < page_size:
                break
            start += page_size
            
        return logs_to_dataframe(all_data)
    except Exception as e:
        print(f"Fetch Month Log Error: {e}")
        if strict:
            raise RuntimeError("อ่านรายการตรวจจาก Supabase ไม่สำเร็จ") from e
        return pd.DataFrame()

@st.cache_data(ttl=60, show_spinner=False)
def fetch_machine_month_logs_for_excel(machine_id, year_month, target_day=None):
    """Read only this machine's rows; never treat a failed query as an empty month."""
    if not supabase:
        raise RuntimeError("ไม่สามารถเชื่อมต่อ Supabase เพื่อสร้างไฟล์ Excel")
    # รวมรหัสเก่าที่เคยใช้ก่อนเปลี่ยนทะเบียนรถ เพื่อให้ประวัติยังแสดงในแบบฟอร์มใหม่
    historical_ids = [machine_id]
    if machine_id == "CAR-1ฒถ-5252":
        historical_ids.append("CAR-2ฒถ-5252")
    all_data = []
    page_size = 500
    offset = 0
    try:
        while True:
            query = supabase.table("maintenance_logs").select(LOG_COLUMNS)\
                .eq("year_month", year_month)\
                .in_("machine_id", historical_ids)
            if target_day is not None:
                query = query.eq("day_num", int(target_day))
            res = query.order("id").range(offset, offset + page_size - 1).execute()
            batch = res.data or []
            all_data.extend(batch)
            if len(batch) < page_size:
                break
            offset += page_size
    except Exception as exc:
        print(f"Excel fetch machine logs error: {exc}")
        raise RuntimeError("อ่านรายการตรวจของเครื่องจาก Supabase ไม่สำเร็จ") from exc
    return logs_to_dataframe(all_data)

def fetch_machine_all_month_logs(machine_id, year_month, month_logs=None, strict=False, target_day=None):
    if strict and month_logs is None:
        return fetch_machine_month_logs_for_excel(machine_id, year_month, target_day=target_day)
    df = fetch_month_logs(year_month, strict=strict) if month_logs is None else month_logs
    if df.empty or "Machine_ID" not in df.columns:
        return pd.DataFrame()
    target = str(machine_id).strip().upper()
    normalized_ids = df["Machine_ID"].astype(str).str.strip().str.upper()
    return df[normalized_ids.eq(target)].copy()

def generate_excel_bytes(machine_id, year_month, m_type, target_day=None, raise_on_data_error=False):
    import openpyxl
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter, range_boundaries

    def ensure_maintenance_manager_footer(ws):
        """คืนข้อความท้ายแบบฟอร์มที่เดิมอาจเป็น Shape และหายเมื่อ openpyxl บันทึกไฟล์"""
        manager_label = "ผู้จัดการแผนกซ่อมบำรุง"
        document_revision = "FM-MN-07 Rev.00"

        # หากต้นฉบับมีข้อความทั้งสองบรรทัดอยู่แล้ว ห้ามเติมซ้ำ เพราะจะซ้อนกับฟอร์มเดิม
        existing_values = {
            str(cell.value or "").strip()
            for row in ws.iter_rows()
            for cell in row
            if cell.value not in (None, "")
        }
        if manager_label in existing_values and document_revision in existing_values:
            return

        # แม่แบบเก่าบางไฟล์ใช้ Text Box/Shape ซึ่ง openpyxl ไม่เก็บไว้
        # จึงเขียนข้อความลงเซลล์จริงบริเวณท้ายหน้ากระดาษก่อนบันทึก
        print_max_row = ws.max_row
        try:
            print_ranges = list(ws.print_area.ranges)
            if print_ranges:
                print_max_row = max(cell_range.max_row for cell_range in print_ranges)
        except Exception:
            try:
                print_area_text = str(ws.print_area).split("!")[-1].replace("'", "")
                _, _, _, print_max_row = range_boundaries(print_area_text)
            except Exception:
                pass

        preferred_rows = [
            max(1, print_max_row - 2),
            max(1, print_max_row - 3),
            max(1, print_max_row - 1),
        ]
        footer_row = preferred_rows[0]
        for candidate_row in preferred_rows:
            if all(ws.cell(candidate_row, col_no).value in (None, "") for col_no in range(27, 34)):
                footer_row = candidate_row
                break

        # ถ้าแม่แบบกำหนดช่องรวมท้ายฟอร์มไว้ ให้เขียนที่เซลล์ซ้ายบนของช่องนั้น
        # เช่น BAND SAW ชุดหลักใช้ AB18:AG18 ซึ่งจะรักษาฟอนต์ Angsana New 16
        footer_cell = None
        for merged_range in ws.merged_cells.ranges:
            if (
                merged_range.min_row <= footer_row <= merged_range.max_row
                and merged_range.min_col >= 27
                and merged_range.max_col == 33
            ):
                footer_cell = ws.cell(merged_range.min_row, merged_range.min_col)
                break

        if footer_cell is None:
            footer_cell = ws.cell(footer_row, 27)  # fallback คอลัมน์ AA
            footer_cell.font = Font(name="Tahoma", size=8)
            footer_cell.alignment = Alignment(horizontal="left", vertical="center")

        footer_cell.value = manager_label

        # รหัสเอกสารอยู่ใต้ชื่อผู้จัดการในฟอร์มต้นฉบับ BAND SAW
        # และถูกขั้นตอนล้างข้อมูลรายวันล้างไปพร้อมกัน จึงต้องคืนค่าหลังสุดเช่นเดียวกัน
        revision_row = footer_row + 1
        revision_cell = None
        for merged_range in ws.merged_cells.ranges:
            if (
                merged_range.min_row <= revision_row <= merged_range.max_row
                and merged_range.min_col >= 27
                and merged_range.max_col == 33
            ):
                revision_cell = ws.cell(merged_range.min_row, merged_range.min_col)
                break

        if revision_cell is None:
            revision_cell = ws.cell(revision_row, 27)
            revision_cell.font = Font(name="Tahoma", size=8)
            revision_cell.alignment = Alignment(horizontal="center", vertical="center")

        revision_cell.value = document_revision

    def capture_template_footer(ws):
        """จำข้อความส่วนท้ายจากแม่แบบจริงของแต่ละเครื่องก่อนล้างข้อมูลรายวัน"""
        footer_tokens = ("ผู้จัดการแผนกซ่อมบำรุง", "FM-MN-07", "Rev.")
        captured = []
        for row in ws.iter_rows():
            for cell in row:
                value_text = str(cell.value or "").strip()
                if value_text and any(token in value_text for token in footer_tokens):
                    captured.append((cell.coordinate, cell.value))
        return captured

    def restore_template_footer(ws, captured):
        """คืนข้อความส่วนท้ายลงเซลล์เดิม โดยคงฟอนต์/กรอบ/การจัดวางจากแม่แบบ"""
        for coordinate, value in captured:
            set_cell_value_safe(ws, coordinate, value)

    def validate_band_saw_template_layout(ws):
        """ล็อกโครงสร้างตามแม่แบบ BAND SAW ชุดล่าสุดที่ผู้ใช้กำหนด"""
        bottom_merges = {str(cell_range) for cell_range in ws.merged_cells.ranges}
        if (
            "บันทึกเพิ่มเติม" not in str(ws["B15"].value or "")
            or "AB18:AG18" not in bottom_merges
            or "AB19:AG19" not in bottom_merges
        ):
            raise RuntimeError(
                "แม่แบบ BAND SAW ไม่ใช่เอกสารชุดหลักล่าสุด: "
                "ต้องมีบันทึกเพิ่มเติม B15, ผู้จัดการ AB18:AG18 และรหัสเอกสาร AB19:AG19"
            )

    def validate_vehicle_template_layout(ws):
        """ตรวจแม่แบบรถชุดหลัก โดยไม่แทรก ลบ หรือขยับแถวของเอกสาร"""
        expected_item_numbers = list(range(1, 13))
        actual_item_numbers = [ws.cell(row=row_no, column=1).value for row_no in range(6, 18)]
        try:
            actual_item_numbers = [int(value) for value in actual_item_numbers]
        except (TypeError, ValueError):
            actual_item_numbers = []

        battery_text = str(ws["B17"].value or "").strip()
        note_label = str(ws["B22"].value or "").strip()
        note_merge_exists = any(str(cell_range) == "B23:AG23" for cell_range in ws.merged_cells.ranges)

        if (
            actual_item_numbers != expected_item_numbers
            or "แบตเตอรี่" not in battery_text
            or "บันทึกเพิ่มเติม" not in note_label
            or not note_merge_exists
        ):
            raise RuntimeError(
                "แม่แบบรถยนต์ไม่ใช่เอกสารชุดหลักล่าสุด: "
                "ต้องมีข้อ 1-12 ที่แถว 6-17, บันทึกเพิ่มเติม B22 และพื้นที่ B23:AG23"
            )

    def sync_revised_checklist_layout(ws, machine_id, machine_type):
        """ปรับข้อความหัวข้อใน Excel เฉพาะเครื่องที่มีการยกเลิกหัวข้อตรวจ"""
        machine_code = str(machine_id).upper().strip()
        original_slot_count = None
        checklist_key = None

        if machine_type == "MILLING" or machine_code.startswith("MILLING-"):
            original_slot_count, checklist_key = 11, "MILLING"
        elif machine_code == "GRINDING-01":
            original_slot_count, checklist_key = 9, "GRINDING-01"
        elif machine_code == "GRINDING-02":
            original_slot_count, checklist_key = 9, "GRINDING-02"
        elif machine_code == "QC-02":
            original_slot_count, checklist_key = 5, "QC-02"

        if not checklist_key:
            return None

        revised_items = CHECKLISTS[checklist_key]
        for slot_idx in range(original_slot_count):
            row_no = 6 + slot_idx
            if slot_idx < len(revised_items):
                set_cell_value_safe(ws, f"A{row_no}", slot_idx + 1)
                set_cell_value_safe(ws, f"B{row_no}", revised_items[slot_idx])
            else:
                set_cell_value_safe(ws, f"A{row_no}", None)
                set_cell_value_safe(ws, f"B{row_no}", None)
        return revised_items

    excel_file_name = f"FM-MN-07_{machine_id}.xlsx"
    target_excel_path = os.path.join(BASE_FOLDER, excel_file_name)
    if not os.path.isfile(target_excel_path): return None
    
    try:
        df_logs = fetch_machine_all_month_logs(machine_id, year_month,
                                               strict=True, target_day=target_day)
    except RuntimeError as exc:
        if raise_on_data_error:
            raise
        st.error(f"❌ ยังสร้าง Excel ไม่ได้: {exc} กรุณาลองใหม่หลังฐานข้อมูลกลับมาทำงาน")
        return None
    if target_day is not None and not df_logs.empty:
        df_logs = df_logs[df_logs["Day_Num"].eq(int(target_day))].copy()
    try:
        wb = openpyxl.load_workbook(target_excel_path, data_only=False)
        ws = wb.active
        # QC แต่ละหมายเลขวางส่วนท้ายคนละแถว จึงยึดตำแหน่งจากแม่แบบของเครื่องนั้นโดยตรง
        template_footer = capture_template_footer(ws)
        if m_type == "BAND SAW":
            validate_band_saw_template_layout(ws)
        if m_type == "VEHICLE":
            # เอกสารรถชุดที่ผู้ใช้ส่งล่าสุดเป็นแม่แบบหลัก ห้ามโค้ดเปลี่ยนโครงสร้าง
            validate_vehicle_template_layout(ws)
            # ปรับเฉพาะหัวแบบฟอร์มให้ตรงกับรหัสรถที่เลือก โดยไม่แตะตำแหน่งแถว/ลายเซ็น
            vehicle_plate = machine_id.split("-", 1)[1] if "-" in machine_id else machine_id
            ws["A1"] = f"ใบตรวจสอบสภาพรถยนต์ {vehicle_plate}"
            ws["AB1"] = machine_id
            ws.print_area = "A1:AG29"
            ws.page_setup.orientation = "landscape"
            ws.page_setup.paperSize = ws.PAPERSIZE_A4
            ws.sheet_properties.pageSetUpPr.fitToPage = True
            ws.page_margins.left = 0
            ws.page_margins.right = 0
            ws.page_margins.top = 0
            ws.page_margins.bottom = 0
            ws.page_margins.header = 0
            ws.page_margins.footer = 0
        revised_excel_items = sync_revised_checklist_layout(ws, machine_id, m_type)
        t_row, boss_row, n_cell = get_coordinates_by_machine(machine_id, m_type)
        center_align = Alignment(horizontal='center', vertical='center')
        
        # ⚡ 1. ล้างข้อมูลรอยติ๊กเก่า วันที่ 1-31 ทุกข้อตรวจ และช่องลงชื่อ ให้สะอาดก่อนเสมอ
        for d in range(1, 32):
            col_letter = get_column_letter(2 + d)
            # ล้างรอยติ๊กข้อตรวจ (แถว 6 ถึง 21)
            for r in range(6, 22):
                # BAND SAW ใช้ AB18:AG18 และ AB19:AG19 เป็นส่วนท้ายเอกสาร
                # ไม่ใช่ช่องข้อมูลรายวัน จึงต้องรักษาข้อความต้นฉบับไว้
                if m_type == "BAND SAW" and r in (18, 19):
                    continue
                set_cell_value_safe(ws, f"{col_letter}{r}", None)
            # ล้างช่องชื่อช่างและชื่อหัวหน้า
            set_cell_value_safe(ws, f"{col_letter}{t_row}", None)
            set_cell_value_safe(ws, f"{col_letter}{boss_row}", None)
        # ล้างช่องบันทึกเพิ่มเติม
        set_cell_value_safe(ws, n_cell, None)
        
        # ⚡ 2. นำข้อมูล Log เฉพาะของเดือนที่เลือก (year_month) มาเขียนลงตาราง
        if not df_logs.empty:
            df_logs = df_logs.sort_values(by="Timestamp")
            notes_accumulator = []
            
            for _, row in df_logs.iterrows():
                day_val = int(row["Day_Num"])
                if not (1 <= day_val <= 31):
                    continue
                    
                col_letter = get_column_letter(2 + day_val)
                role_val = str(row["Role"]).strip().lower()
                tech_boss_name = str(row["Tech_Name"]).strip()
                
                if role_val == "tech":
                    status_val = str(row["Status"]).strip()
                    item_idx = int(row["Item_No"])
                    original_item_idx = item_idx
                    checklist_text = str(row.get("Checklist_Item", "")).strip()
                    note_val = str(row["Note"]).strip()

                    # ประวัติเดิมอาจยังใช้หมายเลขก่อนยกเลิกหัวข้อ จึงจับคู่ด้วยข้อความ
                    # เพื่อให้รอยติ๊กของหัวข้อที่ยังใช้อยู่เลื่อนไปยังแถวใหม่อย่างถูกต้อง
                    if revised_excel_items is not None and item_idx > 0:
                        try:
                            item_idx = revised_excel_items.index(checklist_text) + 1
                        except ValueError:
                            item_idx = 0
                    
                    if item_idx > 0:
                        cell_coord = f"{col_letter}{5 + item_idx}"
                        
                        if "ไม่ได้ทำงาน" in status_val or status_val == "-":
                            mark = "-"
                        elif "แก้ไข" in status_val and "ปกติ" in status_val:
                            mark = "⨂"
                        elif "ปกติ" in status_val and "แก้ไข" not in status_val:
                            mark = "/"
                        elif "ต้องแก้ไข" in status_val or "ไม่ได้" in status_val:
                            mark = "X"
                        else:
                            mark = "-"
                            
                        set_cell_value_safe(ws, cell_coord, mark, center_align)
                        
                        if note_val and note_val.lower() != "nan":
                            notes_accumulator.append(f"[วันที่ {day_val}]: ข้อ {item_idx} {note_val}")
                    elif item_idx == ADDITIONAL_ISSUE_ITEM_NO:
                        if note_val and note_val.lower() != "nan":
                            notes_accumulator.append(f"[วันที่ {day_val}]: ปัญหาเพิ่มเติม {note_val}")
                    elif original_item_idx > 0 and note_val and note_val.lower() != "nan":
                        notes_accumulator.append(
                            f"[วันที่ {day_val}]: หัวข้อเดิมที่ยกเลิกแล้ว {checklist_text} - {note_val}"
                        )
                        
                    if tech_boss_name and tech_boss_name.lower() != "nan":
                        set_cell_value_safe(ws, f"{col_letter}{t_row}", tech_boss_name, Alignment(text_rotation=90, horizontal='center', vertical='center'))
                elif role_val == "boss":
                    if tech_boss_name and tech_boss_name.lower() != "nan":
                        set_cell_value_safe(ws, f"{col_letter}{boss_row}", tech_boss_name, Alignment(text_rotation=90, horizontal="center", vertical="center"))

            # บันทึกหมายเหตุลงช่องบันทึกเพิ่มเติม
            if notes_accumulator:
                combined_notes = ", ".join(notes_accumulator)
                set_cell_value_safe(ws, n_cell, combined_notes)

        # คืนข้อความส่วนท้ายของทุกฟอร์มลงตำแหน่งเดิมจากแม่แบบ หลังล้างข้อมูลรายวันเสร็จ
        restore_template_footer(ws, template_footer)

        # BAND SAW แม่แบบเก่าบางรุ่นอาจเก็บข้อความเป็น Shape จึงมี fallback เฉพาะประเภทนี้
        # ใช้การคืนส่วนท้ายเฉพาะ BAND SAW ชุดที่ตรวจโครงสร้างแล้วเท่านั้น
        # ฟอร์มเครื่องประเภทอื่นอาจวางข้อความต่างตำแหน่ง จึงห้ามเติมข้อความแบบเหมารวม
        if m_type == "BAND SAW":
            ensure_maintenance_manager_footer(ws)

        output_stream = BytesIO()
        wb.save(output_stream)
        wb.close()
        data = output_stream.getvalue()
        output_stream.close()
        gc.collect()
        return data
    except Exception as e:
        print(f"Generate Excel Error: {e}")
        return None

def zip_all_factory_excel(year_month_key, target_day=None):
    zip_buffer = BytesIO()
    has_file = False
    try:
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            for m_id in MACHINES.keys():
                m_type = get_machine_type_by_id(m_id)
                excel_bytes = generate_excel_bytes(m_id, year_month_key, m_type,
                                                    target_day=target_day, raise_on_data_error=True)
                if excel_bytes:
                    period_tag = f"Day_{target_day}" if target_day is not None else year_month_key
                    zip_file.writestr(f"FM-MN-07_{m_id}_{period_tag}.xlsx", excel_bytes)
                    has_file = True
        if not has_file: return None
        zip_buffer.seek(0)
        gc.collect()
        return zip_buffer
    except Exception as e:
        print(f"Zip All Excel Error: {e}")
        if isinstance(e, RuntimeError):
            st.error("❌ อ่านฐานข้อมูลไม่สำเร็จ จึงยังไม่สร้าง ZIP ของ Excel กรุณาลองใหม่หลังตรวจ Supabase")
        return None

def zip_all_factory_excel_multi(year_month_keys):
    """รวม Excel หลายเดือนใน ZIP เดียว และแยกโฟลเดอร์ตามเดือน"""
    zip_buffer = BytesIO()
    has_file = False
    try:
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            for year_month_key in year_month_keys:
                for m_id in MACHINES.keys():
                    m_type = get_machine_type_by_id(m_id)
                    excel_bytes = generate_excel_bytes(
                        m_id, year_month_key, m_type,
                        target_day=None, raise_on_data_error=True
                    )
                    if excel_bytes:
                        file_name = f"FM-MN-07_{m_id}_{year_month_key}.xlsx"
                        zip_file.writestr(f"{year_month_key}/{file_name}", excel_bytes)
                        has_file = True
        if not has_file:
            return None
        zip_buffer.seek(0)
        gc.collect()
        return zip_buffer
    except Exception as e:
        print(f"Zip Multi Month Excel Error: {e}")
        if isinstance(e, RuntimeError):
            st.error("❌ อ่านฐานข้อมูลไม่สำเร็จ จึงยังไม่สร้าง ZIP ของ Excel กรุณาลองใหม่หลังตรวจ Supabase")
        return None

# --- PHOTO & DUAL STORAGE (LOCAL + SUPABASE CLOUD) ---
def send_line_alert(msg_text):
    import requests
    if not LINE_ACCESS_TOKEN or not LINE_TARGET_ID:
        print("LINE alert skipped: missing LINE_ACCESS_TOKEN or LINE_TARGET_ID")
        return
    url = 'https://api.line.me/v2/bot/message/push'
    headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {LINE_ACCESS_TOKEN}'}
    payload = {"to": LINE_TARGET_ID, "messages": [{"type": "text", "text": msg_text}]}
    try: requests.post(url, headers=headers, data=json.dumps(payload), timeout=5)
    except Exception as e: print(f"ส่งไลน์ไม่สำเร็จ: {e}")

def normalize_uploaded_image(uploaded_file):
    """หมุน ย่อ และบีบอัดภาพทุกชนิดเป็น JPEG ก่อนบันทึก/อัปโหลด"""
    original_ext = os.path.splitext(uploaded_file.name)[1].lower()
    file_bytes = uploaded_file.getvalue()

    try:
        from PIL import Image, ImageOps

        if original_ext in (".heic", ".heif"):
            from pillow_heif import register_heif_opener
            register_heif_opener()

        with Image.open(BytesIO(file_bytes)) as image:
            # แก้ภาพหมุนจากโทรศัพท์ และลดความละเอียดโดยรักษาสัดส่วนเดิม
            image = ImageOps.exif_transpose(image)

            # JPEG ไม่มี alpha: วางภาพโปร่งใสบนพื้นสีขาวก่อนแปลง
            if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
                rgba_image = image.convert("RGBA")
                rgb_image = Image.new("RGB", rgba_image.size, "white")
                rgb_image.paste(rgba_image, mask=rgba_image.getchannel("A"))
                image = rgb_image
            else:
                image = image.convert("RGB")

            max_image_side = 1920
            image.thumbnail((max_image_side, max_image_side), Image.Resampling.LANCZOS)

            jpeg_buffer = BytesIO()
            image.save(
                jpeg_buffer,
                format="JPEG",
                quality=82,
                optimize=True,
                progressive=True,
            )
            return jpeg_buffer.getvalue(), ".jpg", "image/jpeg"
    except ImportError:
        if original_ext in (".heic", ".heif"):
            raise RuntimeError("ระบบยังไม่มี pillow-heif กรุณาเพิ่ม pillow-heif ใน requirements.txt แล้ว Deploy ใหม่")
        raise RuntimeError("ระบบยังไม่มี Pillow กรุณาเพิ่ม pillow ใน requirements.txt แล้ว Deploy ใหม่")
    except Exception as exc:
        raise RuntimeError(f"ย่อหรือบีบอัดรูปภาพไม่สำเร็จ ({uploaded_file.name}): {exc}")


# Supabase Storage ใช้ชื่อโฟลเดอร์ ASCII สำหรับรถที่รหัสทะเบียนมีอักษรไทย
# เพื่อป้องกันปัญหา URL/path encoding แต่ยังค้นโฟลเดอร์ชื่อเดิมเพื่อรองรับรูปย้อนหลัง
VEHICLE_PHOTO_STORAGE_KEYS = {
    "CAR-2ฒข-5050": "CAR-5050",
    "CAR-2ฒฆ-5151": "CAR-5151",
    "CAR-1ฒถ-5252": "CAR-5252",
    "CAR-2ฒถ-5252": "CAR-5252",  # QR/รหัสเดิมก่อนเปลี่ยนทะเบียนในระบบ
    "CAR-2ฒข-5353": "CAR-5353",
}

def photo_storage_machine_keys(machine_id):
    """คืนชื่อโฟลเดอร์หลักแบบปลอดภัย และชื่อเดิมสำหรับค้นข้อมูลย้อนหลัง"""
    raw_key = str(machine_id).strip()
    primary_key = VEHICLE_PHOTO_STORAGE_KEYS.get(raw_key, raw_key)
    keys = [primary_key]
    if raw_key not in keys:
        keys.append(raw_key)
    if primary_key == "CAR-5252" and "CAR-2ฒถ-5252" not in keys:
        keys.append("CAR-2ฒถ-5252")
    return keys


def save_uploaded_photos_dict(machine_id, day_num, uploaded_photos_dict, current_date_obj=None):
    if current_date_obj is None: current_date_obj = thailand_today()
    current_year_month = current_date_obj.strftime("%Y_%B")

    # เตรียมและตรวจทุกไฟล์ก่อน เพื่อไม่ให้เกิดการบันทึกเพียงบางรูป
    prepared_photos = []
    try:
        for item_idx, photo_data in uploaded_photos_dict.items():
            for f_order, uploaded_file in enumerate(photo_data.get("files", []), 1):
                file_bytes, file_ext, content_type = normalize_uploaded_image(uploaded_file)
                item_file_tag = "additional_issue" if int(item_idx) == ADDITIONAL_ISSUE_ITEM_NO else str(item_idx)
                file_name = f"photo_item_{item_file_tag}_{f_order}{file_ext}"
                prepared_photos.append((file_name, file_bytes, content_type))
    except RuntimeError as exc:
        return False, str(exc)

    local_day_dir = os.path.join(BASE_FOLDER, "maintenance_photos", str(machine_id), current_year_month, f"Day_{day_num}")
    os.makedirs(local_day_dir, exist_ok=True)

    upload_errors = []
    storage_machine_key = photo_storage_machine_keys(machine_id)[0]
    for file_name, file_bytes, content_type in prepared_photos:
        full_local_path = os.path.join(local_day_dir, file_name)
        with open(full_local_path, "wb") as f_out:
            f_out.write(file_bytes)

        if supabase:
            try:
                storage_path = f"{storage_machine_key}/{current_year_month}/Day_{day_num}/{file_name}"
                supabase.storage.from_("maintenance-photos").upload(
                    storage_path, file_bytes,
                    {"content-type": content_type, "upsert": "true"}
                )
            except Exception as e_up:
                print(f"Photo Supabase Upload Error: {e_up}")
                upload_errors.append(f"{file_name}: {e_up}")
        else:
            upload_errors.append("ไม่สามารถเชื่อมต่อ Supabase Storage ได้")

    # ห้ามบันทึก Log ต่อและห้ามแจ้งว่าสำเร็จ หากรูปบังคับขึ้น Cloud ไม่ครบ
    if upload_errors:
        gc.collect()
        return False, " | ".join(upload_errors[:3])
    gc.collect()
    return True, ""

def get_machine_photos(machine_id, year_month, day_num):
    photos = []
    # Cloud เป็นแหล่งข้อมูลหลัก เพราะ local disk ของ Streamlit Cloud ไม่ถาวร
    if supabase:
        seen_photo_names = set()
        for storage_machine_key in photo_storage_machine_keys(machine_id):
            try:
                folder_path = f"{storage_machine_key}/{year_month}/Day_{day_num}"
                files = supabase.storage.from_("maintenance-photos").list(folder_path)
                if files:
                    for f in sorted(files, key=lambda x: x.get("name", "")):
                        f_name = f.get("name")
                        if (
                            f_name
                            and f_name not in seen_photo_names
                            and f_name.lower().endswith(('.png', '.jpg', '.jpeg'))
                        ):
                            file_data = supabase.storage.from_("maintenance-photos").download(f"{folder_path}/{f_name}")
                            photos.append((f_name, file_data))
                            seen_photo_names.add(f_name)
            except Exception as e_sb:
                print(f"Supabase fetch photo error [{storage_machine_key}]: {e_sb}")

    # ใช้ local เป็น fallback เมื่อ Cloud ไม่มีข้อมูลหรือเชื่อมต่อไม่ได้
    if not photos:
        local_dir = os.path.join(BASE_FOLDER, "maintenance_photos", str(machine_id), year_month, f"Day_{day_num}")
        if os.path.exists(local_dir):
            for f in sorted(os.listdir(local_dir)):
                if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                    try:
                        with open(os.path.join(local_dir, f), "rb") as f_img:
                            photos.append((f, f_img.read()))
                    except Exception:
                        pass
    return photos

def list_storage_files_recursive(prefix=""):
    """คืน path ของไฟล์ทั้งหมดใน Supabase Storage รวมทุกโฟลเดอร์ย่อย"""
    if not supabase:
        return []
    paths = []
    entries = supabase.storage.from_("maintenance-photos").list(prefix)
    for entry in entries or []:
        name = entry.get("name")
        if not name:
            continue
        path = f"{prefix}/{name}" if prefix else name
        if entry.get("id") is not None or entry.get("metadata"):
            paths.append(path)
        else:
            paths.extend(list_storage_files_recursive(path))
    return paths

def delete_all_storage_photos():
    paths = list_storage_files_recursive()
    for start in range(0, len(paths), 100):
        supabase.storage.from_("maintenance-photos").remove(paths[start:start + 100])
    return len(paths)

PHOTO_DEPARTMENTS = [
    "ทั้งโรงงาน", "CNC", "GRINDING", "CRANE", "COMPRESSOR", "QC",
    "MILLING", "MIG CO2", "ARGON", "รถยนต์และรถบรรทุก",
    "เครื่องจักรอื่น ๆ (ตัด/กลึง/โฟคลิฟ)"
]

def machine_codes_by_department(filter_type):
    selected = []
    for machine_code in MACHINES:
        code = machine_code.upper()
        match = (
            filter_type == "ทั้งโรงงาน"
            or (filter_type == "CNC" and "CNC" in code)
            or (filter_type == "GRINDING" and "GRINDING" in code and "CUTTER" not in code)
            or (filter_type == "CRANE" and "CRANE" in code)
            or (filter_type == "COMPRESSOR" and "COMP-" in code)
            or (filter_type == "QC" and "QC-" in code)
            or (filter_type == "MILLING" and "MILLING" in code)
            or (filter_type == "MIG CO2" and "MIG" in code)
            or (filter_type == "ARGON" and "ARGON" in code)
            or (filter_type == "รถยนต์และรถบรรทุก" and (code.startswith("CAR-") or code.startswith("TRUCK-")))
            or (
                filter_type == "เครื่องจักรอื่น ๆ (ตัด/กลึง/โฟคลิฟ)"
                and any(k in code for k in ["CUTTING", "LATHE", "FORKLIFT", "WELDING_ALUMINUM", "BAND SAW", "CUTTER GRINDING"])
            )
        )
        if match:
            selected.append(machine_code)
    return selected

def zip_single_machine_photos(machine_id, target_date_obj, target_day=None):
    current_year_month = target_date_obj.strftime("%Y_%B")
    zip_buffer = BytesIO()
    has_file = False
    
    try:
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            days_to_check = [target_day] if target_day else range(1, 32)
                
            for d in days_to_check:
                photos = get_machine_photos(machine_id, current_year_month, d)
                for f_name, f_bytes in photos:
                    zip_file.writestr(f"Day_{d}/{f_name}", f_bytes)
                    has_file = True
                    
        if not has_file: return None
        zip_buffer.seek(0)
        gc.collect()
        return zip_buffer
    except Exception as e:
        print(f"Zip Machine Photos Error: {e}")
        return None

def zip_all_factory_photos_by_filter(filter_type="ทั้งโรงงาน", target_date_obj=None, target_day=None):
    if target_date_obj is None: target_date_obj = thailand_today()
    current_year_month = target_date_obj.strftime("%Y_%B")
    zip_buffer = BytesIO()
    has_file = False
    
    try:
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            days_to_check = [int(target_day)] if target_day is not None else range(1, 32)
            for machine_code in machine_codes_by_department(filter_type):
                for d in days_to_check:
                    photos = get_machine_photos(machine_code, current_year_month, d)
                    for f_name, f_bytes in photos:
                        zip_file.writestr(f"{machine_code}/Day_{d}/{f_name}", f_bytes)
                        has_file = True
                            
        if not has_file: return None
        zip_buffer.seek(0)
        gc.collect()
        return zip_buffer
    except Exception as e:
        print(f"Zip Filter Photos Error: {e}")
        return None

def delete_photos_by_department_and_period(filter_type, target_date_obj, period_scope):
    """ลบรูปตามแผนกและช่วงเวลา ทั้ง Cloud และ local fallback"""
    machine_codes = machine_codes_by_department(filter_type)
    year_month = target_date_obj.strftime("%Y_%B")
    day_num = target_date_obj.day
    cloud_paths = []

    for machine_code in machine_codes:
        if period_scope == "เฉพาะวันที่เลือก":
            local_target = os.path.join(BASE_FOLDER, "maintenance_photos", machine_code, year_month, f"Day_{day_num}")
        elif period_scope == "ทั้งเดือนที่เลือก":
            local_target = os.path.join(BASE_FOLDER, "maintenance_photos", machine_code, year_month)
        else:  # ทั้งหมดของแผนก
            local_target = os.path.join(BASE_FOLDER, "maintenance_photos", machine_code)

        if supabase:
            for storage_machine_key in photo_storage_machine_keys(machine_code):
                if period_scope == "เฉพาะวันที่เลือก":
                    prefix = f"{storage_machine_key}/{year_month}/Day_{day_num}"
                elif period_scope == "ทั้งเดือนที่เลือก":
                    prefix = f"{storage_machine_key}/{year_month}"
                else:
                    prefix = storage_machine_key
                cloud_paths.extend(list_storage_files_recursive(prefix))
        if os.path.exists(local_target):
            shutil.rmtree(local_target)

    if supabase:
        for start in range(0, len(cloud_paths), 100):
            supabase.storage.from_("maintenance-photos").remove(cloud_paths[start:start + 100])
    return len(cloud_paths), len(machine_codes)

def build_factory_issue_print_html(month_logs, year_month_key):
    """สร้างรายงาน HTML สำหรับ Print / Save as PDF แยกปัญหาตามเครื่องจักร"""
    required = {"Note", "Role", "Machine_ID"}
    if month_logs.empty or not required.issubset(month_logs.columns):
        return None

    notes = month_logs[
        month_logs["Note"].notna()
        & month_logs["Note"].astype(str).str.strip().ne("")
        & month_logs["Note"].astype(str).str.strip().str.lower().ne("nan")
        & month_logs["Role"].astype(str).str.strip().str.lower().eq("tech")
    ].copy()
    if notes.empty:
        return None

    # เรียงรายงานตามลำดับทะเบียนเครื่องของโรงงาน ไม่ใช้การเรียงตัวอักษร
    # รถยนต์ใช้ลำดับที่หน้างานกำหนด: 5050, 5151, 5252, 5353 และรถบรรทุก
    vehicle_print_order = [
        "CAR-2ฒข-5050",
        "CAR-2ฒฆ-5151",
        "CAR-1ฒถ-5252",
        "CAR-2ฒข-5353",
        "Truck-83-2329",
    ]
    machine_print_order = [
        machine_code for machine_code in MACHINES
        if machine_code not in vehicle_print_order
    ] + vehicle_print_order
    machine_order_map = {
        machine_code: order_no
        for order_no, machine_code in enumerate(machine_print_order)
    }

    notes["_Machine_Order"] = (
        notes["Machine_ID"].astype(str).str.strip().map(machine_order_map)
        .fillna(len(machine_print_order))
    )
    notes = notes.sort_values(
        ["_Machine_Order", "Machine_ID", "Day_Num", "Item_No", "Timestamp"]
    )
    sections, total_issues = [], 0
    for machine_code, rows in notes.groupby("Machine_ID", sort=False):
        machine_code = str(machine_code).strip()
        checklist_issue_rows, additional_issue_rows = [], []

        # นับจำนวนรายการของแต่ละวันแยกตามชนิดตาราง เพื่อรวมช่องวันที่ด้วย rowspan
        checklist_day_counts, additional_day_counts = {}, {}
        for _, count_row in rows.iterrows():
            day_key = str(count_row.get("Day_Num", ""))
            try:
                count_item_no = int(count_row.get("Item_No", 0))
            except (TypeError, ValueError):
                count_item_no = 0
            target_counts = (
                additional_day_counts
                if count_item_no == ADDITIONAL_ISSUE_ITEM_NO
                else checklist_day_counts
            )
            target_counts[day_key] = target_counts.get(day_key, 0) + 1

        checklist_seen_days, additional_seen_days = set(), set()
        for _, row in rows.iterrows():
            total_issues += 1
            safe = lambda value: html.escape(str(value if pd.notna(value) else ""))
            item_no = int(row.get("Item_No", 0))
            day_key = str(row.get("Day_Num", ""))
            if item_no == ADDITIONAL_ISSUE_ITEM_NO:
                date_cell = ""
                if day_key not in additional_seen_days:
                    additional_seen_days.add(day_key)
                    date_cell = (
                        f"<td class='merged-date' rowspan='{additional_day_counts.get(day_key, 1)}'>"
                        f"{safe(row.get('Day_Num', ''))}</td>"
                    )
                additional_issue_rows.append((
                    day_key,
                    f"<tr>{date_cell}"
                    f"<td>{safe(row.get('Note', ''))}</td><td>{safe(row.get('Status', ''))}</td>"
                    f"<td>{safe(row.get('Tech_Name', ''))}</td></tr>"
                ))
            else:
                date_cell = ""
                if day_key not in checklist_seen_days:
                    checklist_seen_days.add(day_key)
                    date_cell = (
                        f"<td class='merged-date' rowspan='{checklist_day_counts.get(day_key, 1)}'>"
                        f"{safe(row.get('Day_Num', ''))}</td>"
                    )
                checklist_issue_rows.append((
                    day_key,
                    f"<tr>{date_cell}<td>{safe(item_no)}</td>"
                    f"<td class='checklist-item'>{safe(row.get('Checklist_Item', ''))}</td><td>{safe(row.get('Status', ''))}</td>"
                    f"<td>{safe(row.get('Note', ''))}</td><td>{safe(row.get('Tech_Name', ''))}</td></tr>"
                ))

        def render_day_groups(row_items):
            """สร้าง tbody แยกตามวัน เพื่อไม่ให้รายการวันเดียวกันถูกตัดข้ามหน้า"""
            grouped_rows = {}
            for grouped_day, row_html in row_items:
                grouped_rows.setdefault(grouped_day, []).append(row_html)
            return "".join(
                f"<tbody class='day-group'>{''.join(day_rows)}</tbody>"
                for day_rows in grouped_rows.values()
            )

        checklist_table = ""
        if checklist_issue_rows:
            checklist_table = (
                "<div class='sub-title'>ปัญหาที่พบตามหัวข้อ Checklist</div>"
                "<table class='checklist-table'><thead><tr><th>วันที่</th><th>ข้อ</th><th>หัวข้อตรวจ</th><th>ผลตรวจ</th>"
                "<th>รายละเอียดปัญหา/การแก้ไข</th><th>ผู้ตรวจ</th></tr></thead>"
                f"{render_day_groups(checklist_issue_rows)}</table>"
            )
        additional_table = ""
        if additional_issue_rows:
            additional_table = (
                "<div class='additional-title'>รายงานปัญหาเพิ่มเติม (นอกเหนือจาก Checklist)</div>"
                "<table class='additional-table'><thead><tr><th>วันที่</th><th>รายละเอียดปัญหา/การแก้ไข</th>"
                "<th>สถานะ</th><th>ผู้ตรวจ</th></tr></thead>"
                f"{render_day_groups(additional_issue_rows)}</table>"
            )
        machine_issue_count = len(checklist_issue_rows) + len(additional_issue_rows)
        sections.append(
            "<section class='machine'>"
            f"<h2>{html.escape(machine_code)} - {html.escape(MACHINES.get(machine_code, machine_code))}</h2>"
            f"<div class='count'>จำนวนรายการที่บันทึก: {machine_issue_count} รายการ</div>"
            f"{checklist_table}{additional_table}</section>"
        )

    created_at = thailand_now().strftime("%d/%m/%Y %H:%M")
    report_document = f"""<!doctype html><html lang='th'><head><meta charset='utf-8'>
<title>Factory Issues - {html.escape(year_month_key)}</title><style>
@page {{ size:A4 landscape; margin:12mm; }} * {{ box-sizing:border-box; }}
body {{ font-family:Tahoma,'Noto Sans Thai',Arial,sans-serif; color:#172033; margin:0; font-size:10pt; }}
h1 {{ margin:0 0 4px; color:#8b1e2d; font-size:20pt; }} .meta {{ color:#526070; margin-bottom:14px; }}
.summary {{ background:#f7ecee; border-left:5px solid #8b1e2d; padding:8px 12px; margin-bottom:14px; }}
.machine {{ break-inside:auto; page-break-inside:auto; margin:0 0 15px; }}
h2 {{ color:white; background:#8b1e2d; padding:7px 10px; margin:0; font-size:13pt; }}
.count {{ border:1px solid #ccd2da; border-bottom:0; padding:5px 8px; font-weight:bold; }}
.sub-title {{ background:#e9edf2; border:1px solid #aeb7c2; border-bottom:0; padding:5px 8px; font-weight:bold; }}
.additional-title {{ background:#fff2cc; border:1px solid #d6b656; border-bottom:0; padding:6px 8px; font-weight:bold; color:#7a4b00; margin-top:8px; }}
table {{ width:100%; border-collapse:collapse; table-layout:fixed; }}
thead {{ display:table-header-group; }}
tr {{ break-inside:avoid; page-break-inside:avoid; }}
.day-group {{ break-inside:avoid; page-break-inside:avoid; }}
h2,.count,.sub-title,.additional-title {{ break-after:avoid; page-break-after:avoid; }}
th,td {{ border:1px solid #aeb7c2; padding:5px; vertical-align:top; overflow-wrap:anywhere; }}
th {{ background:#e9edf2; text-align:center; }}
.merged-date {{ vertical-align:middle !important; text-align:center; font-weight:bold; background:#f7f9fb; }}
.checklist-table td.checklist-item {{ text-align:left !important; }}
.checklist-table th:nth-child(1),.checklist-table td:nth-child(1) {{ width:6%; text-align:center; }}
.checklist-table th:nth-child(2),.checklist-table td:nth-child(2) {{ width:5%; text-align:center; }}
.checklist-table th:nth-child(3),.checklist-table td:nth-child(3) {{ width:27%; }}
.checklist-table th:nth-child(4),.checklist-table td:nth-child(4) {{ width:14%; }}
.checklist-table th:nth-child(5),.checklist-table td:nth-child(5) {{ width:34%; }}
.checklist-table th:nth-child(6),.checklist-table td:nth-child(6) {{ width:14%; }}
.additional-table th:nth-child(1),.additional-table td:nth-child(1) {{ width:8%; text-align:center; }}
.additional-table th:nth-child(2),.additional-table td:nth-child(2) {{ width:58%; }}
.additional-table th:nth-child(3),.additional-table td:nth-child(3) {{ width:17%; }}
.additional-table th:nth-child(4),.additional-table td:nth-child(4) {{ width:17%; }}
.footer {{ margin-top:10px; color:#687386; text-align:right; font-size:8pt; }}
</style></head><body><h1>รายงานรายการปัญหาสะสมของเครื่องจักรทั้งโรงงาน</h1>
<div class='meta'>PHOLLAWAT ENGINEERING SUPPLY CO., LTD. | เดือนข้อมูล: {html.escape(year_month_key)} | จัดทำเมื่อ: {created_at}</div>
<div class='summary'>เครื่องที่มีการบันทึกปัญหา {len(sections)} เครื่อง | รวม {total_issues} รายการ</div>
{''.join(sections)}<div class='footer'>Smart Factory PM SYSTEM - FM-MN-07</div></body></html>"""

    document_json = json.dumps(report_document, ensure_ascii=False).replace("</", "<\\/")
    return f"""<button onclick='printIssueReport()' style='width:100%;padding:12px;border:0;border-radius:8px;background:#8b1e2d;color:white;font-size:16px;font-weight:bold;cursor:pointer;'>🖨️ พิมพ์ / บันทึก PDF รายการปัญหาสะสมทั้งโรงงาน</button>
<script>function printIssueReport() {{ const w=window.open('', '_blank'); if(!w){{alert('กรุณาอนุญาต Pop-up ของเว็บไซต์ก่อนสั่งพิมพ์ PDF');return;}} w.document.open();w.document.write({document_json});w.document.close();w.onload=()=>{{w.focus();w.print();}}; }}</script>"""

# --- 3. UI NAVIGATION SIDEBAR & QUERY PARAMETERS ---
# Page configuration and access check run before database initialization.

query_params = st.query_params
raw_role = query_params.get("role", "tech")
is_boss_link = str(raw_role).strip().lower() == "boss"

if is_boss_link:
    user_role = "🔐 Engineer/ผู้ตรวจสอบ"
else:
    st.sidebar.title("🏢 เมนูควบคุมโรงงานรวม")
    user_role = st.sidebar.radio("เลือกสิทธิ์การเข้าใช้งานด้านล่าง:", [
        "🔧 ช่างเทคนิค (ส่งฟอร์ม)",
        "🔐 Engineer/ผู้ตรวจสอบ",
        "👑 ผู้บริหารสูงสุด (Big Boss Zone)"
    ])

raw_machine_id = query_params.get("id", "CNC3X-01")
if isinstance(raw_machine_id, list): machine_id = str(raw_machine_id[0]).strip()
else: machine_id = str(raw_machine_id).strip()
machine_id = machine_id.replace("%20", " ")

# รองรับ QR Code เดิมหลังเปลี่ยนทะเบียนรถ โดยแปลงเป็นรหัสปัจจุบันก่อนแสดงผลและบันทึก
MACHINE_ID_ALIASES = {
    "CAR-2ฒถ-5252": "CAR-1ฒถ-5252",
}
machine_id = MACHINE_ID_ALIASES.get(machine_id, machine_id)

m_type_selected = get_machine_type_by_id(machine_id)

# หน้า Engineer/ผู้บริหารต้องใช้ pandas แต่หน้าช่างไม่ต้องโหลดไลบรารีขนาดใหญ่นี้
if user_role != "🔧 ช่างเทคนิค (ส่งฟอร์ม)":
    import pandas as pd

def enable_required_photo_camera_uploads(allow_gallery=False):
    """ตั้งค่าช่องรูป: CNC No.1 เปิดคลังได้ ส่วนเครื่องอื่นขอกล้องหลังเมื่อรองรับ"""
    capture_action = (
        "input.removeAttribute('capture');"
        if allow_gallery
        else "input.setAttribute('capture', 'environment');"
    )
    camera_script = """
        <script>
        (() => {
          const parentDoc = window.parent.document;
          const patchCameraInputs = () => {
            parentDoc.querySelectorAll('input[type="file"]').forEach((input) => {
              input.setAttribute('accept', 'image/*');
              __CAPTURE_ACTION__
            });
          };
          patchCameraInputs();
          const observer = new MutationObserver(patchCameraInputs);
          observer.observe(parentDoc.body, {childList: true, subtree: true});
        })();
        </script>
        """.replace("__CAPTURE_ACTION__", capture_action)
    components.html(
        camera_script,
        height=0,
        width=0,
    )

# ==========================================
# 🔧 [โหมดที่ 1: ฝั่งช่างเทคนิคส่งฟอร์มประจำวัน]
# ==========================================
if user_role == "🔧 ช่างเทคนิค (ส่งฟอร์ม)":
    if os.path.exists("Logo_Pes.png"): st.image("Logo_Pes.png", width=240)
    st.caption("PHOLLAWAT ENGINEERING SUPPLY CO., LTD.")

    # Samsung A23 ที่ใช้ตรวจ CNC No.1 ต้องเปิดตัวเลือกไฟล์/คลังภาพได้
    # จึงไม่ใส่ capture เฉพาะเครื่องนี้ ส่วนเครื่องอื่นยังคงขอกล้องหลัง
    # เปิดใช้กับทุกเครื่องเพื่อรองรับรูปของปัญหาเพิ่มเติมนอก Checklist
    enable_required_photo_camera_uploads(allow_gallery=(machine_id == "CNC3X-01"))

    st.title(f"📋 ใบตรวจสอบเครื่อง {machine_id} ประจำวัน")
    st.info("📄 มาตรฐานระบบคุณภาพโรงงาน: **FM-MN-07 Rev.00**")

    if machine_id in MACHINES: st.success(f"⚙️ คุณกำลังตรวจเครื่อง: **{machine_id} ({MACHINES[machine_id]})**")
    else: st.error(f"⚠️ ไม่พบรหัสเครื่อง '{machine_id}' ในทะเบียนกลาง")
    st.divider()

    report_date = st.date_input("📆 เลือกวันที่ตรวจสอบงานฟอร์ม:", value=thailand_today())
    current_day = report_date.day
    year_month_key = report_date.strftime("%Y_%B")

    with st.form("pm_form"):
        tech_name = st.text_input("👤 ชื่อช่างผู้ตรวจเช็ค (ผู้รับผิดชอบ)", placeholder="ระบุชื่อ-นามสกุลของคุณ")
        results, uploaded_photos = {}, {}
        current_checklist = CHECKLISTS.get(m_type_selected, CHECKLISTS["CNC"])
        required_photo_indexes = PHOTO_RULES.get(m_type_selected, [])

        if required_photo_indexes:
            st.info("📷 หัวข้อบังคับรูปต้องมีอย่างน้อย 1 รูปก่อนส่ง และสามารถกดเครื่องหมาย + เพื่อเพิ่มรูปในหัวข้อเดิมได้ไม่จำกัด")
        
        for i, item in enumerate(current_checklist, 1):
            st.write(f"**{i}. {item}**")
            status = st.radio(f"ผลการตรวจข้อ {i}", ["ใช้งานได้ปกติ", "ทำการแก้ไขใช้งานได้ปกติ", "ใช้งานไม่ได้ต้องแก้ไข", "ไม่ได้ทำงาน"], horizontal=True, key=f"check_{i}", label_visibility="collapsed", index=None)
            if i in required_photo_indexes:
                st.write("📷 *บังคับมีรูปหลักฐานหัวข้อนี้ก่อนส่งรายงาน*")
                uploaded_files = st.file_uploader(
                    f"📷 ถ่าย/เพิ่มรูปข้อ {i}",
                    type=["jpg", "jpeg", "png", "heic", "heif"],
                    key=f"required_multi_photos_{m_type_selected}_{i}",
                    accept_multiple_files=True,
                )
                evidence_present = bool(uploaded_files)
                uploaded_photos[i] = {
                    "files": uploaded_files,
                    "evidence_present": evidence_present,
                    "index": i,
                }
            note = st.text_input(f"หมายเหตุ/อาการเสีย (ข้อ {i})", key=f"note_{i}", placeholder="ระบุรายละเอียดหากพบจุดพังหรือบันทึกงานซ่อมแก้ไข")
            results[item] = {"status": status, "note": note}
            st.divider()

        st.write("### ⚠️ รายงานปัญหาเพิ่มเติม (นอกเหนือจาก Checklist)")
        additional_issue_found = st.checkbox(
            "พบปัญหาเพิ่มเติมที่ไม่ตรงกับหัวข้อ Checklist",
            key="additional_issue_found",
        )
        additional_issue_detail = st.text_area(
            "รายละเอียดปัญหาเพิ่มเติม",
            key="additional_issue_detail",
            placeholder="ระบุอาการ จุดที่พบ และรายละเอียดของปัญหา",
        )
        additional_issue_action = st.text_area(
            "การแก้ไขเบื้องต้น (ถ้ามี)",
            key="additional_issue_action",
            placeholder="ระบุสิ่งที่ดำเนินการแล้ว หรือสิ่งที่ต้องติดตามแก้ไข",
        )
        additional_issue_files = st.file_uploader(
            "📷 ถ่าย/เพิ่มรูปปัญหาเพิ่มเติม",
            type=["jpg", "jpeg", "png", "heic", "heif"],
            key=f"additional_issue_photos_{m_type_selected}",
            accept_multiple_files=True,
        )
        if additional_issue_found:
            uploaded_photos[ADDITIONAL_ISSUE_ITEM_NO] = {
                "files": additional_issue_files,
                "evidence_present": bool(additional_issue_files),
                "index": ADDITIONAL_ISSUE_ITEM_NO,
            }
            st.caption("เมื่อเลือกว่าพบปัญหา ระบบจะบังคับกรอกรายละเอียดและแนบอย่างน้อย 1 รูป")

        submitted = st.form_submit_button("💾 ส่งรายงานการตรวจเช็คประจำวัน (SUBMIT)")

    if submitted:
        if machine_id not in MACHINES: st.error("❌ รหัสเครื่องจักรไม่ถูกต้อง")
        elif not tech_name: st.error("❌ กรุณาระบุชื่อผู้ตรวจสอบก่อนส่งรายงานครับ!")
        elif any(results[item]["status"] is None for item in current_checklist): st.error("❌ ปฏิเสธการบันทึก! ช่างยังเลือกผลการตรวจสอบไม่ครบทุกหัวข้อ")
        elif any(not uploaded_photos[idx].get("evidence_present", False) for idx in required_photo_indexes): st.error(f"❌ ปฏิเสธการบันทึกฟอร์ม! กรุณาเพิ่มรูปหลักฐานประจำข้อ {required_photo_indexes} ให้ครบก่อนกดส่งครับ")
        elif additional_issue_found and not additional_issue_detail.strip(): st.error("❌ กรุณาระบุรายละเอียดปัญหาเพิ่มเติมก่อนส่งรายงาน")
        elif additional_issue_found and not additional_issue_files: st.error("❌ กรุณาแนบรูปปัญหาเพิ่มเติมอย่างน้อย 1 รูปก่อนส่งรายงาน")
        else:
            photo_saved, photo_error = save_uploaded_photos_dict(
                machine_id, current_day, uploaded_photos, current_date_obj=report_date
            )
            if not photo_saved:
                st.error(f"❌ บันทึกรูปภาพไม่สำเร็จ: {photo_error}")
                st.stop()

            logs_to_save = []
            for i, item in enumerate(current_checklist, 1):
                logs_to_save.append({
                    "machine_id": machine_id,
                    "day_num": int(current_day),
                    "year_month": year_month_key,
                    "tech_name": tech_name,
                    "item_no": int(i),
                    "checklist_item": item,
                    "status": str(results[item]["status"]).strip(),
                    "note": str(results[item]["note"]).strip(),
                    "role": "tech"
                })
            additional_issue_note = ""
            if additional_issue_found:
                additional_issue_note = f"รายละเอียดปัญหา: {additional_issue_detail.strip()}"
                if additional_issue_action.strip():
                    additional_issue_note += f" | การแก้ไขเบื้องต้น: {additional_issue_action.strip()}"
                logs_to_save.append({
                    "machine_id": machine_id,
                    "day_num": int(current_day),
                    "year_month": year_month_key,
                    "tech_name": tech_name,
                    "item_no": ADDITIONAL_ISSUE_ITEM_NO,
                    "checklist_item": ADDITIONAL_ISSUE_LABEL,
                    "status": "พบปัญหาเพิ่มเติม",
                    "note": additional_issue_note,
                    "role": "tech",
                })
            if not save_log_to_supabase_bulk(logs_to_save):
                st.error("❌ บันทึกฐานข้อมูลไม่สำเร็จ: " + st.session_state.get("last_save_error", "โปรดดู Streamlit Logs"))
                st.stop()

            fails, fixed_items = [], []
            for i, item in enumerate(current_checklist, 1):
                status_val = str(results[item]["status"]).strip()
                note_val = str(results[item]["note"]).strip()
                if "ไม่ได้" in status_val or "ต้องแก้ไข" in status_val: fails.append(f"- ข้อ {i}. {item}" + (f" ({note_val})" if note_val else ""))
                elif "ทำการแก้ไข" in status_val: fixed_items.append(f"- ข้อ {i}. {item}" + (f" ({note_val})" if note_val else ""))
            
            boss_review_url = f"{DEFAULT_APP_URL}/?role=boss&id={quote(machine_id, safe='')}"
            audit_tag = f"\n\n📂 [คลิกเปิดตรวจรายงานและดูภาพหลักฐานคลาวด์]:\n👉 {boss_review_url}"
            
            if fails or additional_issue_found:
                summary_msg = f"\n🚨 [แจ้งซ่อมด่วนจากใบตรวจเช็ค ISO]\n🔧 เครื่อง: {MACHINES[machine_id]}\n📅 วันที่: {current_time_str}\n👤 ผู้ตรวจ: {tech_name}"
                if fails:
                    summary_msg += "\n\n❌ รายการที่ไม่ผ่านมาตรฐาน:\n" + "\n".join(fails)
                if fixed_items: summary_msg += "\n\n🛠️ รายการที่ช่างแก้ไขเสร็จทันที:\n" + "\n".join(fixed_items)
                if additional_issue_found:
                    summary_msg += f"\n\n⚠️ ปัญหาเพิ่มเติมนอก Checklist:\n- {additional_issue_note}"
                send_line_alert(summary_msg + audit_tag)
                st.warning("พบจุดบกพร่อง! ส่งการแจ้งเตือนเตือนเข้าไลน์กลุ่มช่างแล้ว")
            else:
                ok_msg = f"\n🎉 [รายงานเครื่องจักรปกติ - ISO]\n🔧 เครื่อง: {MACHINES[machine_id]}\n📅 วันที่: {current_time_str}\n✅ ผลการตรวจสอบ: ปกติทุกหัวข้อ\n👤 ผู้ตรวจสอบ: {tech_name}"
                if fixed_items: ok_msg += "\n\n🛠️ รายการที่ช่างแก้ไขหน้างานสำเร็จ (ลงตาราง ⨂):\n" + "\n".join(fixed_items)
                send_line_alert(ok_msg + audit_tag)
            st.success(f"🎉 บันทึกรายงานเครื่อง {machine_id} สำเร็จ! ข้อมูลรอยติ๊กและรูปภาพอัปเดตเรียบร้อยแล้ว")

# ==========================================
# 🔐 [โหมดที่ 2: ฝั่งหัวหน้างาน ดูบอร์ดตรวจเช็ค/กดอนุมัติ]
# ==========================================
elif user_role == "🔐 Engineer/ผู้ตรวจสอบ":
    if os.path.exists("Logo_Pes.png"): st.image("Logo_Pes.png", width=240)
    st.caption("PHOLLAWAT ENGINEERING SUPPLY CO., LTD.")
    st.title("🔐 หน้าต่างควบคุมระบบตรวจสอบคุณภาพ (สำหรับ Engineer)")
    
    col_date, col_refresh = st.columns([3, 1])
    with col_date:
        selected_date = st.date_input("📆 เลือกวันที่ต้องการตรวจสอบเอกสารและดูรูปภาพย้อนหลัง:", value=thailand_today())
    with col_refresh:
        st.write("")
        st.write("")
        if st.button("🔄 รีเฟรชข้อมูลล่าสุด", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    target_day_check = selected_date.day
    year_month_key = selected_date.strftime("%Y_%B")
    
    st.subheader(f"📅 ประจำวันที่เลือก: {selected_date.strftime('%d/%m/%Y')} (คอลัมน์ Excel ช่องวันที่ {target_day_check})")
    
    password_input = st.text_input("🔑 กรุณากรอกรหัสผ่านเพื่อเข้าสู่ระบบบอร์ดควบคุม Engineer:", type="password")
    if not BOSS_PASSWORD and not BIGBOSS_PASSWORD:
        st.error("❌ ยังไม่ได้ตั้งค่า BOSS_PASSWORD และ BIGBOSS_PASSWORD ใน Streamlit Secrets")
    
    if password_input != "":
        if password_input == BOSS_PASSWORD or password_input == BIGBOSS_PASSWORD:
            st.success("🔓 ยืนยันสิทธิ์: เข้าสู่ระบบตรวจสอบและบันทึกประจำวันได้")
            boss_name = st.text_input("👤 ชื่อผู้ตรวจสอบ/Engineer (บังคับระบุชื่อเพื่อกดอนุมัติ):", value="", placeholder="ระบุชื่อ-นามสกุลของคุณเพื่อลงนามอนุมัติ")
            
            st.divider()
            st.write("### 📊 บอร์ดควบคุมการรายงานตรวจเช็ค ทั้งโรงงาน")
       
            month_logs_all = fetch_month_logs(year_month_key)
            if not month_logs_all.empty and "Day_Num" in month_logs_all.columns:
                day_logs_all = month_logs_all[month_logs_all["Day_Num"].eq(int(target_day_check))]
            else:
                day_logs_all = pd.DataFrame()

            st.write("#### 🖨️ รายงานรายการปัญหาสะสมทั้งโรงงาน")
            issue_print_html = build_factory_issue_print_html(month_logs_all, year_month_key)
            if issue_print_html:
                st.caption("รายงานจะแยกหัวข้อของแต่ละเครื่อง และใช้ข้อมูลปัญหาที่มีการบันทึกหมายเหตุในเดือนที่เลือก")
                components.html(issue_print_html, height=64)
            else:
                st.info("เดือนที่เลือกยังไม่มีรายการปัญหาหรือหมายเหตุสำหรับจัดทำรายงาน PDF")
            st.divider()

            # สร้างดัชนีครั้งเดียว แล้วให้การ์ดทุกเครื่องใช้ข้อมูลในหน่วยความจำร่วมกัน
            # แทนการกรอง DataFrame ทั้งก้อนและยิง Supabase ซ้ำประมาณ 50 รอบ
            day_logs_by_machine = {}
            if not day_logs_all.empty and "Machine_ID" in day_logs_all.columns:
                day_index = day_logs_all["Machine_ID"].astype(str).str.strip().str.upper()
                for normalized_id, indexes in day_logs_all.groupby(day_index).groups.items():
                    day_logs_by_machine[normalized_id] = day_logs_all.loc[indexes]

            month_logs_by_machine = {}
            if not month_logs_all.empty and "Machine_ID" in month_logs_all.columns:
                month_index = month_logs_all["Machine_ID"].astype(str).str.strip().str.upper()
                for normalized_id, indexes in month_logs_all.groupby(month_index).groups.items():
                    month_logs_by_machine[normalized_id] = month_logs_all.loc[indexes]

            @st.fragment
            def render_machine_card(m_id, m_name, m_type_flag):
                approve_state_key = f"approved_{m_id}_{year_month_key}_{target_day_check}"
                
                is_reported = False
                is_approved = st.session_state.get(approve_state_key, False)
                tech_who_checked = ""
                boss_who_approved = st.session_state.get(f"boss_name_{approve_state_key}", "")
                
                target_mid_clean = str(m_id).strip().upper()
                
                df_day = day_logs_by_machine.get(target_mid_clean, pd.DataFrame())
                if not df_day.empty:
                    boss_rows = df_day[df_day["Role"].astype(str).str.strip().str.lower() == "boss"]
                    tech_rows = df_day[df_day["Role"].astype(str).str.strip().str.lower() == "tech"]
                    if not boss_rows.empty:
                        is_approved = True
                        boss_who_approved = str(boss_rows.iloc[0]["Tech_Name"])
                    if not tech_rows.empty:
                        is_reported = True
                        tech_who_checked = str(tech_rows.iloc[0]["Tech_Name"])

                st.info(f"⚙️ **{m_id}**\n{m_name}")
                
                if is_approved:
                    st.success(f"✅ อนุมัติแล้ว โดย: {boss_who_approved}")
                elif is_reported:
                    st.warning(f"📋 ช่างตรวจแล้ว ({tech_who_checked}) - รอหัวหน้าอนุมัติ")
                else:
                    st.caption("⚪ ยังไม่ได้ดำเนินการ")

                if is_approved:
                    st.button(f"🔒 อนุมัติแล้วโดย {boss_who_approved}", key=f"btn_approved_disabled_{m_id}", disabled=True)
                elif not boss_name.strip():
                    st.button(f"⚠️ กรุณาระบุชื่อผู้ตรวจสอบก่อนกดอนุมัติ ({m_id})", key=f"btn_disabled_{m_id}", disabled=True)
                else:
                    if st.button(f"✅ อนุมัติฟอร์มของ {m_id}", key=f"btn_{m_id}"):
                        approval_saved = save_log_to_supabase_bulk([{
                            "machine_id": m_id,
                            "day_num": int(target_day_check),
                            "year_month": year_month_key,
                            "tech_name": boss_name,
                            "item_no": 0,
                            "checklist_item": "BOSS APPROVAL",
                            "status": "APPROVED",
                            "note": "",
                            "role": "boss"
                        }])
                        if approval_saved:
                            st.session_state[approve_state_key] = True
                            st.session_state[f"boss_name_{approve_state_key}"] = boss_name
                            st.toast(f"ลงนามดิจิทัลเครื่อง {m_id} สำเร็จ!", icon="🔥")
                            send_line_alert(f"🔒 [ISO Approved]: หัวหน้างาน/Engineer ({boss_name}) ได้อนุมัติใบตรวจประจำวันที่ {target_day_check} ของเครื่อง {m_id} แล้ว")
                            st.rerun(scope="fragment")
                        else:
                            st.error("❌ บันทึกการอนุมัติไม่สำเร็จ กรุณาลองใหม่")
                
                # ⚡ แสดงรูปภาพหลักฐาน พร้อมชื่อหัวข้อข้อตรวจจริงใต้ภาพ (Caption)
                with st.expander(f"📸 ตรวจรูปภาพหลักฐานวันที่ {target_day_check}"):
                    load_photos = st.toggle("โหลดและแสดงรูปภาพ", key=f"load_photos_{m_id}_{year_month_key}_{target_day_check}")
                    if load_photos:
                        from PIL import Image
                        photos_list = get_machine_photos(m_id, year_month_key, target_day_check)
                        if photos_list:
                            machine_checklist = CHECKLISTS.get(m_type_flag, CHECKLISTS["CNC"])
                            saved_item_descriptions = {}
                            if not df_day.empty:
                                saved_tech_rows = df_day[
                                    df_day["Role"].astype(str).str.strip().str.lower().eq("tech")
                                ]
                                for _, saved_row in saved_tech_rows.iterrows():
                                    saved_item_no = int(saved_row["Item_No"])
                                    if saved_item_no > 0:
                                        saved_item_descriptions[saved_item_no] = str(saved_row["Checklist_Item"])
                            for f_name, f_bytes in photos_list:
                                try:
                                    img_obj = Image.open(BytesIO(f_bytes))
                                    caption_title = f_name
                                    if "item_additional_issue_" in f_name:
                                        caption_title = "⚠️ รูปปัญหาเพิ่มเติม (นอกเหนือจาก Checklist)"
                                    if "item_" in f_name:
                                        try:
                                            item_num = int(f_name.split("item_")[1].split("_")[0])
                                            item_desc = saved_item_descriptions.get(item_num)
                                            if not item_desc and 1 <= item_num <= len(machine_checklist):
                                                item_desc = machine_checklist[item_num - 1]
                                            if item_desc:
                                                caption_title = f"📌 [ข้อ {item_num}] {item_desc}"
                                        except Exception:
                                            pass
                                    st.image(img_obj, caption=caption_title, use_container_width=True)
                                except Exception:
                                    st.warning(f"ไฟล์ภาพ {f_name} ไม่สามารถแสดงได้")
                        else:
                            st.caption(f"ℹ️ วันที่ {target_day_check} ไม่มีรูปภาพหลักฐาน")
                    else:
                        st.caption("เปิดสวิตช์เมื่อต้องการดูรูป ระบบจะไม่ดาวน์โหลดรูปโดยอัตโนมัติ")

                # ดึง Note อาการเสียสะสมของเครื่องนี้
                df_machine_logs = month_logs_by_machine.get(target_mid_clean, pd.DataFrame())
                current_notes_list, additional_notes_list = [], []
                if not df_machine_logs.empty:
                    notes_rows = df_machine_logs[(df_machine_logs["Note"].notnull()) & (df_machine_logs["Note"] != "") & (df_machine_logs["Note"] != "nan")]
                    for _, n_row in notes_rows.iterrows():
                        if int(n_row["Item_No"]) == ADDITIONAL_ISSUE_ITEM_NO:
                            additional_notes_list.append(f"[วันที่ {n_row['Day_Num']}]: {n_row['Note']}")
                        elif int(n_row["Item_No"]) > 0:
                            current_notes_list.append(f"[วันที่ {n_row['Day_Num']}]: ข้อ {n_row['Item_No']} {n_row['Note']}")
                
                current_notes = ", ".join(current_notes_list) if current_notes_list else ""
                st.text_area(f"📝 รายการอาการเสียสะสม ({m_id})", value=current_notes, key=f"note_area_{m_id}", height=100, disabled=True)
                additional_notes = ", ".join(additional_notes_list) if additional_notes_list else ""
                st.text_area(
                    f"⚠️ ปัญหาเพิ่มเติมนอก Checklist ({m_id})",
                    value=additional_notes,
                    key=f"additional_note_area_{m_id}",
                    height=90,
                    disabled=True,
                )

                st.write("---")
                excel_col, zip_day_col, zip_month_col = st.columns(3)
                
                with excel_col:
                    with st.popover("📥 ดึง Excel", use_container_width=True):
                        st.write(f"**ดาวน์โหลดแบบฟอร์ม {m_id}**")
                        if st.button(f"สร้างไฟล์ Excel ({m_id})", key=f"btn_gen_excel_{m_id}"):
                            excel_bytes = generate_excel_bytes(m_id, year_month_key, m_type_flag)
                            if excel_bytes:
                                st.download_button(
                                    label=f"💾 กดบันทึกไฟล์ {m_id}.xlsx", 
                                    data=excel_bytes, 
                                    file_name=f"FM-MN-07_{m_id}.xlsx", 
                                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", 
                                    key=f"dl_confirm_{m_id}",
                                    use_container_width=True
                                )
                            else:
                                st.error("ไม่พบไฟล์แบบฟอร์ม")
                        
                with zip_day_col:
                    with st.popover(f"📸 รูปวันที่ {target_day_check}", use_container_width=True):
                        st.write(f"**รูปภาพประจำวันที่ {target_day_check}**")
                        if st.button(f"สร้างไฟล์ Zip วันนี้ ({m_id})", key=f"btn_gen_zip_day_{m_id}"):
                            zip_day_data = zip_single_machine_photos(m_id, target_date_obj=selected_date, target_day=target_day_check)
                            if zip_day_data:
                                st.download_button(
                                    label=f"💾 กดบันทึกรูป Day {target_day_check}", 
                                    data=zip_day_data, 
                                    file_name=f"Photos_{m_id}_Day_{target_day_check}.zip", 
                                    mime="application/zip", 
                                    key=f"zip_day_confirm_{m_id}",
                                    use_container_width=True
                                )
                            else:
                                st.caption("วันนี้ไม่มีรูปภาพหลักฐาน")
                        
                with zip_month_col:
                    with st.popover("📦 รูปทั้งเดือน", use_container_width=True):
                        st.write(f"**รูปภาพรวมทั้งเดือน {selected_date.strftime('%Y_%B')}**")
                        if st.button(f"สร้างไฟล์ Zip ทั้งเดือน ({m_id})", key=f"btn_gen_zip_month_{m_id}"):
                            zip_month_data = zip_single_machine_photos(m_id, target_date_obj=selected_date, target_day=None)
                            if zip_month_data:
                                st.download_button(
                                    label="💾 กดบันทึกรูปทั้งเดือน", 
                                    data=zip_month_data, 
                                    file_name=f"Photos_{m_id}_Full_{selected_date.strftime('%Y_%B')}.zip", 
                                    mime="application/zip", 
                                    key=f"zip_month_confirm_{m_id}",
                                    use_container_width=True
                                )
                            else:
                                st.caption("เดือนนี้ไม่มีรูปภาพหลักฐาน")
                st.divider()

            # ---- 1. แผนก CNC ----
            st.write("#### 🔹 เครื่อง CNC (9 เครื่อง)")
            cnc_col1, cnc_col2, cnc_col3 = st.columns(3)
            cnc_idx = 0
            for m_id, m_name in MACHINES.items():
                if "CNC" in m_id and "CRANE" not in m_id.upper() and "QC-" not in m_id.upper():
                    with (cnc_col1 if cnc_idx % 3 == 0 else (cnc_col2 if cnc_idx % 3 == 1 else cnc_col3)):
                        render_machine_card(m_id, m_name, "CNC")
                    cnc_idx += 1

            # ---- 2. แผนก GRINDING ----
            st.write("#### 🔹 เครื่องเจียรผิว GRINDING (2 เครื่อง)")
            grind_col1, grind_col2 = st.columns(2)
            grind_idx = 0
            for m_id, m_name in MACHINES.items():
                if "GRINDING" in m_id and "CUTTER" not in m_id:
                    with (grind_col1 if grind_idx % 2 == 0 else grind_col2):
                        render_machine_card(m_id, m_name, "GRINDING")
                    grind_idx += 1

            # ---- 3. แผนก CUTTER GRINDING ----
            st.write("#### 🔹 เครื่องลับคม CUTTER GRINDING (1 เครื่อง)")
            cutter_grind_col1, = st.columns(1)
            with cutter_grind_col1: render_machine_card("CUTTER GRINDING-01", MACHINES["CUTTER GRINDING-01"], "CUTTER GRINDING-01")

            # ---- 4. แผนกปั๊มลม COMPRESSOR ----
            st.write("#### 🔹 เครื่องปั๊มลม AIR COMPRESSOR (2 เครื่อง)")
            comp_col1, comp_col2, comp_col3 = st.columns(3)
            comp_idx = 0
            for m_id, m_name in MACHINES.items():
                if "COMP-" in m_id.upper():
                    with (comp_col1 if comp_idx % 3 == 0 else (comp_col2 if comp_idx % 3 == 1 else comp_col3)):
                        render_machine_card(m_id, m_name, m_id) 
                    comp_idx += 1

            # ---- 5. แผนก CRANE ----
            st.write("#### 🔹 เครน CRANE (2 แผนก)")
            crane_col1, crane_col2 = st.columns(2)
            crane_idx = 0
            for m_id, m_name in MACHINES.items():
                if "CRANE" in m_id.upper() or "Crane" in m_id:
                    with (crane_col1 if crane_idx % 2 == 0 else crane_col2):
                        render_machine_card(m_id, m_name, "Crane no.1" if "no.1" in m_id else "Crane no.2") 
                    crane_idx += 1

            # ---- 6. แผนก QC ----
            st.write("#### 🔹 เครื่องมือวัดคุณภาพ QC (19 เครื่องมือวัด, 2 เครื่องจักรทำงาน)")
            qc_col1, qc_col2, qc_col3 = st.columns(3)
            qc_idx = 0
            for m_id, m_name in MACHINES.items():
                if "QC-" in m_id.upper():
                    with (qc_col1 if qc_idx % 3 == 0 else (qc_col2 if qc_idx % 3 == 1 else qc_col3)):
                        render_machine_card(m_id, m_name, m_id) 
                    qc_idx += 1

            # ---- 7. แผนก MILLING ----
            st.write("#### 🔹 เครื่องมิลลิ่ง MILLING (4 เครื่อง)")
            mill_col1, mill_col2, mill_col3 = st.columns(3)
            mill_idx = 0
            for m_id, m_name in MACHINES.items():
                if "MILLING" in m_id:
                    with (mill_col1 if mill_idx % 3 == 0 else (mill_idx % 3 == 1 and mill_col2 or mill_col3)):
                        render_machine_card(m_id, m_name, "MILLING")
                    mill_idx += 1

            # ---- 8. แผนก LATHE ----
            st.write("#### 🔹 เครื่องกลึง LATHE (1 เครื่อง)")
            lathe_col1, = st.columns(1)
            with lathe_col1: render_machine_card("LATHE-01", MACHINES["LATHE-01"], "LATHE")

            # ---- 9. แผนก CUTTING ----
            st.write("#### 🔹 เครื่องตัด CUTTING (1 เครื่อง)")
            cut_col1, = st.columns(1)
            with cut_col1: render_machine_card("CUTTING-01", MACHINES["CUTTING-01"], "CUTTING")

            # ---- 11. แผนก MIG CO2 ----
            st.write("#### 🔹 เครื่องเชื่อม MIG CO2 (3 เครื่อง)")
            mig_col1, mig_col2, mig_col3 = st.columns(3)
            mig_idx = 0
            for m_id, m_name in MACHINES.items():
                if "MIG" in m_id:
                    with (mig_col1 if mig_idx % 3 == 0 else (mig_col2 if mig_idx % 3 == 1 else mig_col3)):
                        render_machine_card(m_id, m_name, "MIG CO2")
                    mig_idx += 1

            # ---- 12. แผนก ARGON ----
            st.write("#### 🔹 เครื่องเชื่อม ARGON (2 เครื่อง)")
            argon_col1, argon_col2 = st.columns(2)
            argon_idx = 0
            for m_id, m_name in MACHINES.items():
                if "ARGON" in m_id:
                    with (argon_col1 if argon_idx % 2 == 0 else argon_col2):
                        render_machine_card(m_id, m_name, "ARGON")
                    argon_idx += 1

            # ---- 13. แผนก WELDING ALUMINUM ----
            st.write("#### 🔹 เครื่องเชื่อมอลูมิเนียม WELDING ALUMINUM (1 เครื่อง)")
            wel_al_col1, = st.columns(1)
            with wel_al_col1: render_machine_card("WELDING_ALUMINUM-01", MACHINES["WELDING_ALUMINUM-01"], "WELDING_ALUMINUM")

            # ---- 14. แผนก BAND SAW ----
            st.write("#### 🔹 เครื่องเลื่อยสายพาน BAND SAW (3 เครื่อง)")
            saw_col1, saw_col2, saw_col3 = st.columns(3)
            saw_idx = 0
            for m_id, m_name in MACHINES.items():
                if "BAND" in m_id.upper():
                    with (saw_col1 if saw_idx % 3 == 0 else (saw_idx % 3 == 1 and saw_col2 or saw_col3)):
                        render_machine_card(m_id, m_name, "BAND SAW")
                    saw_idx += 1

            # ---- 15. แผนก FORKLIFT ----
            st.write("#### 🔹 รถโฟคลิฟ FORKLIFT (1 เครื่อง)")
            fork_col1, = st.columns(1)
            with fork_col1: render_machine_card("FORKLIFT-01", MACHINES["FORKLIFT-01"], "FORKLIFT")

            # ---- 16. รถยนต์และรถบรรทุก ----
            st.write("#### 🚗 รถยนต์และรถบรรทุก (5 คัน)")
            vehicle_cols = st.columns(3)
            vehicle_order = [
                "CAR-2ฒข-5050",
                "CAR-2ฒฆ-5151",
                "CAR-1ฒถ-5252",
                "CAR-2ฒข-5353",
                "Truck-83-2329",
            ]
            for vehicle_idx, m_id in enumerate(vehicle_order):
                with vehicle_cols[vehicle_idx % 3]:
                    render_machine_card(m_id, MACHINES[m_id], "VEHICLE")
        else:
            st.error("❌ รหัสผ่านไม่ถูกต้อง ไม่พบสิทธิ์เข้าใช้งานระบบตามรหัสนี้ครับ")

# ==========================================
# 👑 [โหมดที่ 3: 👑 พื้นที่ควบคุมผู้บริหารสูงสุด (Big Boss Zone)]
# ==========================================
else:
    if os.path.exists("Logo_Pes.png"): st.image("Logo_Pes.png", width=240)
    st.caption("PHOLLAWAT ENGINEERING SUPPLY CO., LTD.")
    st.title("👑 ศูนย์ควบคุมระบบผู้บริหารสูงสุด (Big Boss Zone)")
    st.info("🔐 พื้นที่ความปลอดภัยระดับสูง สำหรับดาวน์โหลดไฟล์สำรอง พิมพ์คิวอาร์โค้ด และจัดการฐานข้อมูลหลัก")
    
    bigboss_code_input = st.text_input("🔑 กรุณากรอกรหัสผ่านผู้บริหารสูงสุด เพื่อปลดล็อกศูนย์ควบคุม:", type="password", key="bigboss_outside_secret_key")
    if not BIGBOSS_PASSWORD:
        st.error("❌ ยังไม่ได้ตั้งค่า BIGBOSS_PASSWORD ใน Streamlit Secrets")
    
    if bigboss_code_input != "":
        if bigboss_code_input == BIGBOSS_PASSWORD:
            st.success("🎯 ยืนยันสิทธิ์ผู้บริหารสูงสุด สำเร็จ ปลดล็อกเรียบร้อยแล้วครับ!")
            st.divider()
            
            selected_date = st.date_input("📆 เลือกวันที่สำหรับอ้างอิงการดาวน์โหลดข้อมูลย้อนหลัง:", value=thailand_today())
            current_boss_month = selected_date.strftime("%Y_%B")
            
            with st.expander("📊 [เฉพาะผู้บริหารสูงสุด] ดาวน์โหลดไฟล์ Excel รวมทุกเครื่องจักรทั้งโรงงาน (.zip)"):
                excel_period = st.radio(
                    "เลือกช่วงข้อมูล Excel:",
                    ["เฉพาะวันที่เลือก", "เลือกหนึ่งหรือหลายเดือน"],
                    horizontal=True,
                    key="bigboss_excel_period"
                )
                excel_target_day = selected_date.day if excel_period == "เฉพาะวันที่เลือก" else None

                selected_excel_months = [current_boss_month]
                if excel_period == "เลือกหนึ่งหรือหลายเดือน":
                    excel_thai_months = {
                        1: "มกราคม", 2: "กุมภาพันธ์", 3: "มีนาคม", 4: "เมษายน",
                        5: "พฤษภาคม", 6: "มิถุนายน", 7: "กรกฎาคม", 8: "สิงหาคม",
                        9: "กันยายน", 10: "ตุลาคม", 11: "พฤศจิกายน", 12: "ธันวาคม"
                    }
                    current_thai_date = thailand_today()
                    latest_excel_month = max(
                        datetime.date(current_thai_date.year, current_thai_date.month, 1),
                        datetime.date(selected_date.year, selected_date.month, 1)
                    )
                    excel_month_options = [
                        datetime.date(year_num, month_num, 1).strftime("%Y_%B")
                        for year_num in range(latest_excel_month.year, 2019, -1)
                        for month_num in range(12, 0, -1)
                        if datetime.date(year_num, month_num, 1)
                           <= latest_excel_month
                    ]

                    def format_excel_month(year_month_value):
                        parsed_month = datetime.datetime.strptime(year_month_value, "%Y_%B")
                        return f"{excel_thai_months[parsed_month.month]} {parsed_month.year}"

                    selected_excel_months = st.multiselect(
                        "เลือกเดือนที่ต้องการสร้าง Excel (เลือกได้หลายเดือน):",
                        options=excel_month_options,
                        default=[current_boss_month],
                        format_func=format_excel_month,
                        key="bigboss_excel_selected_months"
                    )

                if excel_target_day is not None:
                    excel_period_label = selected_date.strftime("Day_%d_%Y_%m")
                elif len(selected_excel_months) == 1:
                    excel_period_label = selected_excel_months[0]
                else:
                    excel_period_label = f"{len(selected_excel_months)}_Months"

                st.info(f"📂 ระบบจะรวมแบบฟอร์ม Excel (FM-MN-07) ของทุกเครื่อง สำหรับ **{excel_period_label}** เป็นไฟล์ .zip")
                create_excel_disabled = excel_period == "เลือกหนึ่งหรือหลายเดือน" and not selected_excel_months
                if st.button(
                    f"📦 สร้าง Excel ทุกเครื่อง - {excel_period}",
                    type="primary",
                    disabled=create_excel_disabled
                ):
                    with st.spinner("กำลังประกอบไฟล์ Excel ทุกเครื่องจักร กรุณารอสักครู่..."):
                        if excel_target_day is not None:
                            excel_all_zip = zip_all_factory_excel(
                                current_boss_month, target_day=excel_target_day
                            )
                        else:
                            excel_all_zip = zip_all_factory_excel_multi(selected_excel_months)
                        if excel_all_zip:
                            st.download_button(
                                label=f"💾 ดาวน์โหลด Excel ทั้งโรงงาน - {excel_period_label}",
                                data=excel_all_zip,
                                file_name=f"Excel_All_Machines_{excel_period_label}.zip",
                                mime="application/zip"
                            )
                        else:
                            st.error("ไม่สามารถสร้างไฟล์ Zip ได้ หรือไม่พบไฟล์เทมเพลต Excel")

            with st.expander("📦 [เฉพาะผู้บริหารสูงสุด] ดาวน์โหลดไฟล์ดิบฐานข้อมูลหลัก (SUPABASE BACKUP)"):
                st.info("📂 ปุ่มนี้ทำหน้าที่ดึงประวัติข้อมูลใน Supabase ออกมาเป็นไฟล์ .csv (จำกัด 3,000 แถวล่าสุด เพื่อความเสถียร)")
                if supabase:
                    if st.button("📥 เตรียมไฟล์สำรองข้อมูล (CSV)", type="primary"):
                        try:
                            res = supabase.table("maintenance_logs").select("*").order("timestamp", desc=True).limit(3000).execute()
                            if res.data:
                                df_db = pd.DataFrame(res.data)
                                csv_data = df_db.to_csv(index=False, encoding="utf-8-sig")
                                st.download_button(
                                    label="💾 ยืนยันดาวน์โหลดไฟล์ CSV",
                                    data=csv_data,
                                    file_name=f"Backup_Master_Database_{thailand_now().strftime('%Y_%m_%d')}.csv",
                                    mime="text/csv"
                                )
                                gc.collect()
                            else: st.caption("ℹ️ ยังไม่มีข้อมูลบันทึกในฐานข้อมูล Supabase")
                        except Exception as e_db: st.error(f"Error: {e_db}")

            with st.expander("📸 [เฉพาะผู้บริหารสูงสุด] ดาวน์โหลดรูปภาพ PM รวมหมดทั้งโรงงาน (.zip)"):
                dept_target = st.selectbox("เลือกแผนกที่ต้องการดาวน์โหลดรูปภาพ:", PHOTO_DEPARTMENTS, key="photo_download_department")
                photo_period = st.radio(
                    "เลือกช่วงรูปภาพ:", ["เฉพาะวันที่เลือก", "ทั้งเดือนที่เลือก"],
                    horizontal=True, key="photo_download_period"
                )
                photo_target_day = selected_date.day if photo_period == "เฉพาะวันที่เลือก" else None
                photo_period_label = selected_date.strftime("Day_%d_%Y_%m") if photo_target_day else current_boss_month
                st.info(f"📦 รวมรูปแผนก **{dept_target}** ช่วง **{photo_period_label}** เป็นไฟล์ .zip")
                if st.button(f"📦 สร้าง Zip รูป [{dept_target}] - {photo_period}", type="primary"):
                    filtered_zip_data = zip_all_factory_photos_by_filter(
                        filter_type=dept_target, target_date_obj=selected_date, target_day=photo_target_day
                    )
                    if filtered_zip_data:
                        st.download_button(
                            label=f"💾 ดาวน์โหลดรูป [{dept_target}] - {photo_period_label}",
                            data=filtered_zip_data, 
                            file_name=f"Photos_Filter_{dept_target}_{photo_period_label}.zip",
                            mime="application/zip"
                        )
                    else:
                        st.warning(f"⚠️ ไม่พบรูปภาพของแผนก [{dept_target}] ในช่วงที่เลือก")

            with st.expander("🖨️ [เฉพาะผู้บริหารสูงสุด] เครื่องมือพิมพ์ QR Code สำหรับไปแปะหน้าเครื่องจักร"):
                sel_m = st.selectbox("เลือกเครื่องที่ต้องการพิมพ์ QR:", list(MACHINES.keys()), key="bigboss_qr_select_box_outside")
                
                base_web_url = st.text_input(
                    "🔗 ตรวจสอบ Base URL ของระบบ (ต้องขึ้นต้นด้วย https://):", 
                    value=DEFAULT_APP_URL
                )
                
                import qrcode
                qr_url = f"{base_web_url.rstrip('/')}/?id={quote(sel_m, safe='')}" 
                qr = qrcode.make(qr_url)
                buf = BytesIO()
                qr.save(buf)
                st.image(buf, caption=f"QR สำหรับแปะหน้าเครื่อง {MACHINES[sel_m]} (ลิงก์: {qr_url})")
                buf.close()
                gc.collect()

            # ----------------------------------------------------
            # 🧹 กล่องเครื่องมือล้างระบบ แยก 2 ฟังก์ชั่นชัดเจน
            # ----------------------------------------------------
            with st.expander("🧹 [เฉพาะผู้บริหารสูงสุด] กล่องเครื่องมือล้างระบบ (SYSTEM RESET ZONE)"):
                st.warning("⚠️ โซนควบคุมความปลอดภัย: กรุณาตรวจสอบก่อนกดใช้งาน การลบข้อมูลจะไม่สามารถย้อนคืนได้")
                
                col_reset_photos, col_reset_db = st.columns(2)
                
                with col_reset_photos:
                    st.write("#### 📸 1. ลบเฉพาะระบบรูปภาพ")
                    st.caption("เลือกแผนกและช่วงเวลาที่ต้องการลบ โดยไม่กระทบประวัติตารางตรวจ")
                    reset_photo_dept = st.selectbox(
                        "เลือกแผนกที่จะลบรูป:", PHOTO_DEPARTMENTS,
                        key="reset_photo_department"
                    )
                    reset_photo_period = st.radio(
                        "เลือกช่วงรูปที่จะลบ:",
                        ["เฉพาะวันที่เลือก", "ทั้งเดือนที่เลือก", "ทั้งหมดของแผนก"],
                        key="reset_photo_period"
                    )

                    # ตัวเลือกวัน/เดือนสำหรับการลบ แยกจากวันที่ของเมนูดาวน์โหลดด้านบน
                    if reset_photo_period == "เฉพาะวันที่เลือก":
                        reset_target_date = st.date_input(
                            "เลือกวันที่ที่จะลบรูป:",
                            value=selected_date,
                            key="reset_photo_target_date"
                        )
                        reset_scope_label = reset_target_date.strftime("วันที่ %d/%m/%Y")
                    elif reset_photo_period == "ทั้งเดือนที่เลือก":
                        thai_month_names = {
                            1: "มกราคม", 2: "กุมภาพันธ์", 3: "มีนาคม", 4: "เมษายน",
                            5: "พฤษภาคม", 6: "มิถุนายน", 7: "กรกฎาคม", 8: "สิงหาคม",
                            9: "กันยายน", 10: "ตุลาคม", 11: "พฤศจิกายน", 12: "ธันวาคม"
                        }
                        reset_month_col, reset_year_col = st.columns(2)
                        with reset_month_col:
                            reset_month_num = st.selectbox(
                                "เลือกเดือนที่จะลบ:",
                                options=list(range(1, 13)),
                                index=selected_date.month - 1,
                                format_func=lambda month_num: thai_month_names[month_num],
                                key="reset_photo_target_month"
                            )
                        with reset_year_col:
                            reset_year_num = st.number_input(
                                "เลือกปี ค.ศ.:",
                                min_value=2020,
                                max_value=thailand_today().year + 1,
                                value=selected_date.year,
                                step=1,
                                key="reset_photo_target_year"
                            )
                        reset_target_date = datetime.date(int(reset_year_num), int(reset_month_num), 1)
                        reset_scope_label = (
                            f"เดือน {thai_month_names[int(reset_month_num)]} "
                            f"{int(reset_year_num)}"
                        )
                    else:
                        reset_target_date = selected_date
                        reset_scope_label = "ทุกวันและทุกเดือน"

                    st.warning(f"กำลังเลือก: แผนก [{reset_photo_dept}] | {reset_scope_label}")
                    confirm_delete_photos = st.checkbox(
                        f"ยืนยันลบรูปแผนก [{reset_photo_dept}] - {reset_scope_label}",
                        key="confirm_delete_photos_filtered"
                    )
                    if st.button(
                        "🗑️ ลบรูปตามตัวเลือก",
                        type="primary",
                        key="btn_reset_filtered_photos",
                        disabled=(not confirm_delete_photos or not supabase)
                    ):
                        try:
                            deleted_count, affected_machines = delete_photos_by_department_and_period(
                                reset_photo_dept, reset_target_date, reset_photo_period
                            )
                            gc.collect()
                            st.success(
                                f"✅ ลบรูปสำเร็จ {deleted_count} ไฟล์ "
                                f"จากขอบเขต {affected_machines} เครื่อง"
                            )
                            st.toast("ลบรูปตามตัวเลือกสำเร็จ", icon="📸")
                        except Exception as e_st_del:
                            st.error(f"ลบรูปไม่สำเร็จ: {e_st_del}")

                with col_reset_db:
                    st.write("#### 🗄️ 2. ลบเฉพาะประวัติตารางข้อมูล")
                    st.caption("ทำหน้าที่ล้าง Log การตรวจเช็คใน Supabase Database (ไม่ลบไฟล์รูปภาพหลักฐาน)")
                    confirm_delete_db = st.checkbox("ยืนยันว่าต้องการล้างประวัติทั้งหมด", key="confirm_delete_db")
                    if st.button("🧹 สั่งล้างฐานข้อมูลประวัติ", type="primary", key="btn_reset_only_db", disabled=not confirm_delete_db):
                        if supabase:
                            try: 
                                supabase.table("maintenance_logs").delete().neq("id", 0).execute()
                                st.cache_data.clear()
                                gc.collect()
                                st.success("✅ ล้างประวัติตารางข้อมูลใน Supabase เรียบร้อยแล้ว!")
                                st.balloons()
                            except Exception as e_del: 
                                st.error(f"เกิดข้อผิดพลาดในการลบ Database: {e_del}")
                        else:
                            st.error("❌ ไม่สามารถเชื่อมต่อ Supabase ได้")
        else:
            st.error("❌ รหัสผ่านไม่ถูกต้อง ไม่พบสิทธิ์เข้าใช้งานระบบตามรหัสนี้ครับ")
