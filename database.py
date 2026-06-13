from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite
import logging

from google_images_api import fetch_first_image_url


def _sanitize_query(text: str) -> str:
    return (
        text.lower()
        .replace(" ", "-")
        .replace("/", "-")
        .replace("\'", "")
        .replace("\"", "")
    )


def _image_url_for_food_name(name: str) -> str:
    mapping: dict[str, str] = {
        "ข้าวกะเพรา": "pad-krapow",
        "ข้าวมันไก่": "chicken-and-rice",
        "ยำมันกุ้ง": "shrimp-paste-salad",
        "หมูกรอบผัดพริกเกลือ": "crispy-pork-with-chili",
        "ข้าวซอย": "khao-soy",
        "ข้าวหน้าหมูหวาน": "sweet-pork-rice",
        "ผัดผักบุ้งไฟแดง": "stir-fried-morning-glory",
        "ต้มจืดผักกาดดองหมูสับ": "pork-pickled-vegetable-soup",
        "กะเพรากุ้ง": "shrimp-pad-krapow",
        "ข้าวห่อใบบัว": "lotus-leaf-rice",
        "ข้าวเม่า": "grilled-rice-cake",
        "ขนมตาล": "thai-palm-cake",
        "ผัดไทย": "pad-thai",
        "ก๋วยเตี๋ยวต้มยำ": "tom-yum-noodle-soup",
        "ส้มตำ": "som-tam",
        "ลาบ": "larb",
        "ข้าวหมูกรอบ": "crispy-pork-rice",
        "ข้าวผัดปู": "crab-fried-rice",
        "ข้าวแกงกะหรี่": "japanese-curry-rice",
        "ราเมง": "ramen",
        "ซูชิ": "sushi",
        "พิซซ่า": "pizza",
        "เบอร์เกอร์": "burger",
        "สปาเกตตี": "spaghetti",
        "สลัด": "salad",
        "โจ๊ก": "congee",
        "แซนด์วิช": "sandwich",
        "ไข่เจียว": "omelette",
        "เต้าหู้": "tofu",
        "วุ้นเส้น": "glass-noodle-salad",
        "หมูกระทะ": "thai-bbq",
        "ชาบู": "shabu-shabu",
        "บิงซู": "bingsu",
        "พุดดิ้ง": "pudding",
        "ผัดซีอิ๊ว": "pad-see-ew",
        "ก๋วยเตี๋ยวเรือ": "boat-noodle",
        "ข้าวขาหมู": "pork-leg-rice",
        "ข้าวคลุกกะปิ": "khao-kluk-kapi",
        "ต้มข่า": "tom-kha-gai",
        "แกงเขียวหวาน": "green-curry",
        "แกงมัสมั่น": "massaman-curry",
        "แกงพะแนง": "panang-curry",
        "แกงเลียง": "kaeng-liang",
        "ต้มยำกุ้ง": "tom-yam-goong",
        "ไก่ย่าง": "grilled-chicken",
        "ปลากะพง": "sea-bass",
        "ปูผัดผงกะหรี่": "crab-curry",
        "ผัดฉ่า": "pad-cha",
        "ข้าวหมูแดง": "char-siu-rice",
        "ขนมจีน": "thai-rice-noodles",
        "เย็นตาโฟ": "yen-ta-fo",
        "บะหมี่": "egg-noodles",
        "ข้าวยำ": "khao-yam",
        "หมูทอด": "fried-pork",
        "ปอเปี๊ยะ": "spring-rolls",
        "ข้าวเหนียวมะม่วง": "mango-sticky-rice",
        "ขนมถ้วย": "coconut-pudding",
        "ขนมครก": "thai-pancakes",
        "โรตีสายไหม": "roti-sai-mai",
        "บัวลอย": "bua-loi",
        "เฉาก๊วย": "grass-jelly",
        "น้ำเต้าหู้": "soy-milk",
        "ข้าวแช่": "khao-chae",
        "ไก่ทอด": "fried-chicken",
    }
    for key, query in mapping.items():
        if key in name:
            return f"https://source.unsplash.com/featured/1200x800/?{query}"
    return f"https://source.unsplash.com/featured/1200x800/?{_sanitize_query(name)}"


SEED_FOODS: list[dict[str, Any]] = [
    {
        "name": "ข้าวกะเพราไข่ดาว",
        "category": "อาหารตามสั่ง",
        "meal_period": "ทุกมื้อ",
        "price": 60,
        "calories": 650,
        "spicy_level": "ปานกลาง",
        "description": "กะเพรากลิ่นหอม ผัดรสจัดกำลังดี เสิร์ฟพร้อมไข่ดาวเยิ้ม ๆ",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.VQJvpjuj57_kYvpI2kXlSgHaIL&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวมันไก่",
        "category": "อาหารจานเดียว",
        "meal_period": "กลางวัน",
        "price": 55,
        "calories": 585,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวมันหอม ๆ ไก่นุ่ม เสิร์ฟพร้อมน้ำจิ้มรสเด็ดและน้ำซุปร้อน ๆ",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.HB7Pyt-W2OIAwXiq8U1IvAHaFa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ผัดไทยกุ้งสด",
        "category": "เมนูเส้น",
        "meal_period": "ทุกมื้อ",
        "price": 75,
        "calories": 620,
        "spicy_level": "ไม่เผ็ด",
        "description": "เส้นเหนียวนุ่ม ผัดซอสกลมกล่อม พร้อมกุ้งสดและถั่วลิสงคั่ว",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.Whik8MBTG4SSKT92bM41YQHaI7&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ก๋วยเตี๋ยวต้มยำ",
        "category": "เมนูเส้น",
        "meal_period": "ทุกมื้อ",
        "price": 60,
        "calories": 430,
        "spicy_level": "เผ็ด",
        "description": "ก๋วยเตี๋ยวต้มยำรสแซ่บ เปรี้ยว เค็ม หวาน และเผ็ดครบเครื่อง",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.eyH_ZxoqjZ-JiD4AkD9GswHaFj&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ส้มตำไทย",
        "category": "อาหารอีสาน",
        "meal_period": "ทุกมื้อ",
        "price": 50,
        "calories": 180,
        "spicy_level": "เผ็ด",
        "description": "มะละกอกรอบ รสเปรี้ยวหวาน เผ็ดกำลังดี เพิ่มความสดชื่นให้มื้อนี้",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.jSbSP7fDnP-2OVnq3Gv6WwHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ลาบหมู",
        "category": "อาหารอีสาน",
        "meal_period": "เย็น",
        "price": 70,
        "calories": 320,
        "spicy_level": "เผ็ด",
        "description": "ลาบหมูหอมข้าวคั่ว ปรุงรสจัดจ้าน กินคู่ผักสดเข้ากันดี",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.j9VaEpMlHzYrqqE5Fhkf6gHaE8&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวหมูกรอบ",
        "category": "อาหารจานเดียว",
        "meal_period": "กลางวัน",
        "price": 70,
        "calories": 720,
        "spicy_level": "ไม่เผ็ด",
        "description": "หมูกรอบหนังกรุบ เนื้อนุ่ม ราดซอสหวานเค็ม เสิร์ฟบนข้าวสวยร้อน ๆ",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.FkdobTvLCkl9jaaUI_ZjmAHaDp&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวผัดปู",
        "category": "อาหารตามสั่ง",
        "meal_period": "ทุกมื้อ",
        "price": 85,
        "calories": 590,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวผัดเม็ดร่วน หอมกระทะ พร้อมเนื้อปูและต้นหอม",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.zqwuoa0LJRbmxiJvfHJPzgHaEK&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวแกงกะหรี่ญี่ปุ่น",
        "category": "อาหารญี่ปุ่น",
        "meal_period": "ทุกมื้อ",
        "price": 120,
        "calories": 690,
        "spicy_level": "น้อย",
        "description": "แกงกะหรี่ญี่ปุ่นเนื้อเนียน รสนุ่ม เสิร์ฟกับข้าวญี่ปุ่นและของทอด",
        "image_url": "https://ts3.explicit.bing.net/th?id=OIP.kgcCOFbSBvPv3n7dc7WIEQHaFa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ราเมงโชยุ",
        "category": "อาหารญี่ปุ่น",
        "meal_period": "เย็น",
        "price": 145,
        "calories": 680,
        "spicy_level": "ไม่เผ็ด",
        "description": "ราเมงน้ำซุปโชยุหอมกลมกล่อม พร้อมเส้นนุ่ม หมูชาชู และไข่ต้ม",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.nB-a7JtdpAvPmwn6od_bkAHaD4&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ซูชิรวม",
        "category": "อาหารญี่ปุ่น",
        "meal_period": "ทุกมื้อ",
        "price": 180,
        "calories": 460,
        "spicy_level": "ไม่เผ็ด",
        "description": "ซูชิหลากหน้าสำหรับคนเลือกไม่ถูก ได้ชิมหลายคำในจานเดียว",
        "image_url": "https://ts1.explicit.bing.net/th?id=OIP.bxW05ezLNrCgIXnfmH1JNQHaKS&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "พิซซ่ามาร์เกอริตา",
        "category": "อาหารตะวันตก",
        "meal_period": "เย็น",
        "price": 199,
        "calories": 760,
        "spicy_level": "ไม่เผ็ด",
        "description": "พิซซ่าแป้งบาง ชีสหอม ซอสมะเขือเทศ และใบโหระพาแบบเรียบง่าย",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.vM-cVPG6_EiuJL1KGsDSjwHaEK&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "เบอร์เกอร์เนื้อ",
        "category": "อาหารตะวันตก",
        "meal_period": "ทุกมื้อ",
        "price": 150,
        "calories": 820,
        "spicy_level": "ไม่เผ็ด",
        "description": "เบอร์เกอร์เนื้อฉ่ำ ๆ พร้อมชีส ผักสด และซอสเข้มข้น",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.uSCvk1DOLm0FOOsnnLszJgHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "สปาเกตตีขี้เมาทะเล",
        "category": "อาหารตะวันตก",
        "meal_period": "เย็น",
        "price": 135,
        "calories": 610,
        "spicy_level": "เผ็ด",
        "description": "สปาเกตตีผัดขี้เมารสจัดจ้าน หอมสมุนไพรไทย พร้อมอาหารทะเล",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.4q-P4GFJJeFCN3N7H0zaGwHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "สลัดผักอโวคาโด",
        "category": "อาหารสุขภาพ",
        "meal_period": "ทุกมื้อ",
        "price": 110,
        "calories": 290,
        "spicy_level": "ไม่เผ็ด",
        "description": "ผักสดกรอบ อโวคาโดเนื้อนุ่ม และน้ำสลัดรสเบา เหมาะกับวันสบาย ๆ",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.Zw6S3YVINnw9DMdzaAhuzwHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ข้าวไรซ์เบอร์รีอกไก่ย่าง",
        "category": "อาหารสุขภาพ",
        "meal_period": "กลางวัน",
        "price": 95,
        "calories": 440,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวไรซ์เบอร์รีพร้อมอกไก่ย่างและผัก เหมาะกับมื้อที่อยากกินเบา ๆ",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.kuXa1J3-i-sE4u3aCo-cBAHaFj&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "โจ๊กหมูใส่ไข่",
        "category": "อาหารเช้า",
        "meal_period": "เช้า",
        "price": 50,
        "calories": 350,
        "spicy_level": "ไม่เผ็ด",
        "description": "โจ๊กเนื้อเนียนร้อน ๆ พร้อมหมูและไข่ เหมาะกับมื้อเช้าที่สบายท้อง",
        "image_url": "https://ts1.explicit.bing.net/th?id=OIP.C1dHeVTwBOCWfD4L2K0LgAHaJ4&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "แซนด์วิชไข่",
        "category": "อาหารเช้า",
        "meal_period": "เช้า",
        "price": 45,
        "calories": 330,
        "spicy_level": "ไม่เผ็ด",
        "description": "แซนด์วิชไข่ทำง่าย กินสะดวก เหมาะกับเช้าที่ต้องรีบออกจากบ้าน",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.DbZuLi_Ab8BKpLFiG6DcaQHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ข้าวไข่เจียว",
        "category": "อาหารตามสั่ง",
        "meal_period": "ทุกมื้อ",
        "price": 45,
        "calories": 560,
        "spicy_level": "ไม่เผ็ด",
        "description": "เมนูง่าย ๆ แต่ไว้ใจได้ ไข่เจียวฟูหอมเสิร์ฟบนข้าวร้อน ๆ",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.S3XtOJbfWrvBNCeFVpKV7AHaE7&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ข้าวหน้าเต้าหู้ซอสญี่ปุ่น",
        "category": "อาหารมังสวิรัติ",
        "meal_period": "ทุกมื้อ",
        "price": 85,
        "calories": 410,
        "spicy_level": "ไม่เผ็ด",
        "description": "เต้าหู้นุ่มราดซอสญี่ปุ่น เสิร์ฟกับข้าวและผัก เหมาะกับวันที่พักเนื้อสัตว์",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.vL5vZp7P1gTD7Xave8psoAHaFL&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ยำวุ้นเส้น",
        "category": "อาหารตามสั่ง",
        "meal_period": "เย็น",
        "price": 80,
        "calories": 280,
        "spicy_level": "เผ็ด",
        "description": "วุ้นเส้นเหนียวนุ่ม คลุกเครื่องยำรสแซ่บ เหมาะกับมื้อเย็นที่ไม่หนักเกินไป",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.YzzP360ew1pam8JnD9ciZwHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "หมูกระทะ",
        "category": "อาหารแชร์กัน",
        "meal_period": "เย็น",
        "price": 299,
        "calories": 980,
        "spicy_level": "เลือกได้",
        "description": "ตัวเลือกสำหรับวันที่อยากชวนเพื่อนมานั่งกินด้วยกันยาว ๆ",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.dAVe-6XR2Y73pkmLKvUR6AHaE8&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ชาบู",
        "category": "อาหารแชร์กัน",
        "meal_period": "เย็น",
        "price": 349,
        "calories": 900,
        "spicy_level": "เลือกได้",
        "description": "น้ำซุปร้อน ๆ พร้อมเนื้อ ผัก และของกินเล่น เหมาะกับแก๊งเพื่อน",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.Izo9i032znv9ebVmb0I-aAHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "บิงซูสตรอว์เบอร์รี",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 159,
        "calories": 540,
        "spicy_level": "ไม่เผ็ด",
        "description": "น้ำแข็งไสนุ่มละมุน เสิร์ฟกับสตรอว์เบอร์รี เหมาะกับการปิดท้ายมื้ออาหาร",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.HzrVT7ZmVyzDshe6RsoQRgHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "พุดดิ้งคาราเมล",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 65,
        "calories": 260,
        "spicy_level": "ไม่เผ็ด",
        "description": "พุดดิ้งเนื้อเด้งนุ่ม ราดคาราเมลหอมหวาน เมนูประจำตัวของน้องเชฟพุดดิ้ง",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.gs8zv53ZD1rzdcCOT-Zy6wHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ผัดซีอิ๊ว",
        "category": "เมนูเส้น",
        "meal_period": "ทุกมื้อ",
        "price": 70,
        "calories": 540,
        "spicy_level": "ไม่เผ็ด",
        "description": "เส้นใหญ่ผัดซอสซีอิ๊วหวานนุ่ม มีรสเค็มหวานกำลังดีพร้อมผักกรอบ",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.iF3uAAfD9iituD6tcmAJJwHaE8&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ก๋วยเตี๋ยวเรือ",
        "category": "เมนูเส้น",
        "meal_period": "กลางวัน",
        "price": 55,
        "calories": 420,
        "spicy_level": "เผ็ด",
        "description": "น้ำซุปเข้มข้น เพิ่มความหอมด้วยเลือดและเครื่องสมุนไพร เสิร์ฟกับลูกชิ้นและผักสด",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.VvdACjb8wtWM48lrx8xQoAHaFa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวขาหมู",
        "category": "อาหารจานเดียว",
        "meal_period": "กลางวัน",
        "price": 65,
        "calories": 750,
        "spicy_level": "ไม่เผ็ด",
        "description": "ขาหมูต้มพะโล้เนื้อนุ่ม หนังกรอบ เสิร์ฟกับข้าวสวยร้อน ๆ และไข่ต้ม",
        "image_url": "https://ts3.explicit.bing.net/th?id=OIP.voJax6pePvs-FwQMd80vrQHaFa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวคลุกกะปิ",
        "category": "อาหารจานเดียว",
        "meal_period": "กลางวัน",
        "price": 65,
        "calories": 680,
        "spicy_level": "เผ็ด",
        "description": "ข้าวหอมกลิ่นกะปิผัดกับเครื่องเคียงครบครัน ทั้งหมูหวาน ไข่ฝอย และมะม่วง",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.eNLXB74K4oavdprpQF7T0wHaIJ&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ต้มข่าไก่",
        "category": "อาหารไทย",
        "meal_period": "เย็น",
        "price": 85,
        "calories": 360,
        "spicy_level": "น้อย",
        "description": "น้ำซุปกะทิรสกลมกล่อม ใส่ข่าใบมะกรูดและเนื้อไก่นุ่ม พร้อมเห็ดฟาง",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.BZbRsXTyjWmM1bxcgqwmdAHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "แกงเขียวหวานไก่",
        "category": "อาหารไทย",
        "meal_period": "เย็น",
        "price": 120,
        "calories": 540,
        "spicy_level": "น้อย",
        "description": "เนื้อไก่นุ่มในแกงเขียวหวานกะทิล้น ๆ รสหวานกลมกล่อม เสิร์ฟกับข้าวสวยร้อน",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.4m-ZTfHOsob6oirQ_av2sQHaFH&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "แกงมัสมั่นเนื้อ",
        "category": "อาหารไทย",
        "meal_period": "เย็น",
        "price": 130,
        "calories": 620,
        "spicy_level": "น้อย",
        "description": "แกงมัสมั่นเข้มข้นเนื้อนุ่มเครื่องเทศหอม เสิร์ฟพร้อมมันฝรั่งและข้าวสวย",
        "image_url": "https://ts3.explicit.bing.net/th?id=OIP.ORq0ndM3ONmTktVm-DYbzQHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "แกงพะแนงหมู",
        "category": "อาหารไทย",
        "meal_period": "เย็น",
        "price": 115,
        "calories": 580,
        "spicy_level": "ปานกลาง",
        "description": "พะแนงหมูรสเข้มข้น มะเขือพวงกรอบนิด ๆ และกะทิมันเนื้อเนียน",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.hBfTIKMcwhDh66HV2jLP_QHaJQ&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "แกงเลียงผักรวม",
        "category": "อาหารไทย",
        "meal_period": "กลางวัน",
        "price": 75,
        "calories": 220,
        "spicy_level": "ไม่เผ็ด",
        "description": "แกงเลียงผักรวมหลากชนิด เคี่ยวกับกุ้งสด รสหวานกลมกล่อม เหมาะกับมื้อเบา ๆ",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.juHBzw_mcclecL5eQbW3bAHaJz&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ต้มยำกุ้ง",
        "category": "อาหารไทย",
        "meal_period": "ทุกมื้อ",
        "price": 120,
        "calories": 280,
        "spicy_level": "เผ็ด",
        "description": "ต้มยำน้ำใสรสแซ่บจัดจ้าน มีทั้งกุ้งสด เห็ด และสมุนไพรหอม ๆ",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.ic7sSi-4Im55QpBBaTJXzgHaE7&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ส้มตำปูปลาร้า",
        "category": "อาหารอีสาน",
        "meal_period": "เย็น",
        "price": 60,
        "calories": 160,
        "spicy_level": "เผ็ด",
        "description": "ตำไทยเข้มข้นเพิ่มปลาร้าหอม ๆ ปูสด เมล็ดถั่ว และมะพร้าวคั่ว",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.ZLbC88SbHmDbtPuLovst_gHaJG&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ไก่ย่าง",
        "category": "อาหารอีสาน",
        "meal_period": "เย็น",
        "price": 75,
        "calories": 420,
        "spicy_level": "ไม่เผ็ด",
        "description": "ไก่ย่างหนังกรอบ เนื้อนุ่มฉ่ำ เสิร์ฟพร้อมน้ำจิ้มแจ่วรสแซ่บ",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.-6m2s-9_idYfXd02hTffhgHaEK&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ลาบปลาดุก",
        "category": "อาหารอีสาน",
        "meal_period": "เย็น",
        "price": 80,
        "calories": 250,
        "spicy_level": "เผ็ด",
        "description": "ลาบปลาดุกคลุกเครื่องสมุนไพร รสเปรี้ยวเค็มเผ็ดจัด เสิร์ฟกับผักสด",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.B3zPGlEm_v6V2S2460_BPAHaJ4&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ปลากะพงนึ่งมะนาว",
        "category": "อาหารทะเล",
        "meal_period": "เย็น",
        "price": 240,
        "calories": 410,
        "spicy_level": "เผ็ด",
        "description": "ปลากะพงนึ่งราดมะนาวสด ๆ รสจี๊ดจ๊าด หอมสมุนไพร และผักชี",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.uBcBoO2KBf6sACUGTM_9pQHaEK&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ปูผัดผงกะหรี่",
        "category": "อาหารทะเล",
        "meal_period": "เย็น",
        "price": 420,
        "calories": 760,
        "spicy_level": "ไม่เผ็ด",
        "description": "ปูเนื้อหวานผัดผงกะหรี่ซอสเข้มข้น หอมกระทะและพริกไทยดำ",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.kDfP6Q0692K3YP_h799kRgHaEK&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ผัดฉ่าทะเล",
        "category": "อาหารไทย",
        "meal_period": "เย็น",
        "price": 140,
        "calories": 520,
        "spicy_level": "เผ็ด",
        "description": "ทะเลรวมผัดกับเครื่องผัดฉ่ารสจัด จัดเต็มทั้งกุ้ง ปลาหมึก และหอย",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.zm_GGVS3jMSFD3LvWg1ifAHaJQ&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวหมูแดง",
        "category": "อาหารจานเดียว",
        "meal_period": "กลางวัน",
        "price": 60,
        "calories": 680,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวสวยหอมราดหมูแดงหวานเค็ม เสิร์ฟกับไข่ต้มและน้ำราดเข้มข้น",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.SBrzJf7ev875XmmqWinjngHaFA&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวมันไก่ทอด",
        "category": "อาหารจานเดียว",
        "meal_period": "ทุกมื้อ",
        "price": 75,
        "calories": 700,
        "spicy_level": "ไม่เผ็ด",
        "description": "ไก่ทอดกรอบผิว ราดน้ำจิ้มซีอิ๊วและขิง เสิร์ฟกับข้าวมันหอมมะลิ",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.Qw5S73Ry9LuJ0Y3HJBzT5AHaD4&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ขนมจีนน้ำยาปู",
        "category": "อาหารไทย",
        "meal_period": "กลางวัน",
        "price": 95,
        "calories": 460,
        "spicy_level": "น้อย",
        "description": "เส้นขนมจีนนุ่ม ๆ ราดด้วยน้ำยาปูเข้มข้น ใส่ปูม้าสดและผักเคียง",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.T7E1Kn8yVUvaiXchooS65QHaHs&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ขนมจีนน้ำยากะทิ",
        "category": "อาหารไทย",
        "meal_period": "กลางวัน",
        "price": 85,
        "calories": 420,
        "spicy_level": "น้อย",
        "description": "น้ำยากะทิหวานมัน เสิร์ฟกับขนมจีนและผักสด รสชาติเข้มข้นกลมกล่อม",
        "image_url": "https://ts3.explicit.bing.net/th?id=OIP.57KlxdcPjaeua6rcQHeYhgHaFj&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "เย็นตาโฟ",
        "category": "เมนูเส้น",
        "meal_period": "กลางวัน",
        "price": 65,
        "calories": 420,
        "spicy_level": "น้อย",
        "description": "เส้นหมี่น้ำซุปสีชมพู รสเปรี้ยวเค็มหวานพร้อมลูกชิ้นและเกี๊ยวทอด",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.k7MMglJEyEdBvgo4ctD-CgHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "บะหมี่เกี๊ยว",
        "category": "เมนูเส้น",
        "meal_period": "กลางวัน",
        "price": 60,
        "calories": 470,
        "spicy_level": "ไม่เผ็ด",
        "description": "บะหมี่เส้นเล็กคู่เกี๊ยวนุ่ม พร้อมซุปใสและเครื่องหมูปรุงรส",
        "image_url": "https://ts1.explicit.bing.net/th?id=OIP.ze0m546yHpW2hstaaNtwdwHaFa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ขนมจีนซาวน้ำ",
        "category": "อาหารไทย",
        "meal_period": "กลางวัน",
        "price": 75,
        "calories": 360,
        "spicy_level": "ไม่เผ็ด",
        "description": "ขนมจีนราดด้วยกะทิและปลาเค็ม โรยหอมเจียว กินได้ทั้งมื้อกลางวันและเย็น",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP._ihmFmsoDNE7QgOxXvIQRwHaEK&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ข้าวยำ",
        "category": "อาหารไทย",
        "meal_period": "กลางวัน",
        "price": 65,
        "calories": 390,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวคลุกน้ำยำพร้อมเครื่องเคียงไทยเต็ม ๆ ทั้งหมูหยอง ไข่ต้ม ผักสด และมะพร้าวคั่ว",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.OCaIOX1N_xKQXv52s4ngYQHaJ3&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "หมูทอดกระเทียม",
        "category": "อาหารตามสั่ง",
        "meal_period": "กลางวัน",
        "price": 65,
        "calories": 520,
        "spicy_level": "ปานกลาง",
        "description": "หมูชิ้นทอดกรอบนอกนุ่มใน คลุกซอสกระเทียมหอม ๆ เสิร์ฟกับข้าวสวยร้อน ๆ",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.lSC9xw8xPaF9ph3-DHsS5AHaEK&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ไข่เจียวปู",
        "category": "อาหารตามสั่ง",
        "meal_period": "เช้า",
        "price": 70,
        "calories": 450,
        "spicy_level": "ไม่เผ็ด",
        "description": "ไข่เจียวฟูกรอบไส้เนื้อปูสด ชีสเยิ้ม เสิร์ฟพร้อมพริกน้ำปลาและข้าวสวย",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.25evL5eRQ_QzgsV6ZWFpGwHaEI&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ปอเปี๊ยะสด",
        "category": "อาหารว่าง",
        "meal_period": "ของว่าง",
        "price": 55,
        "calories": 240,
        "spicy_level": "ไม่เผ็ด",
        "description": "ปอเปี๊ยะสดใส่ผักสด กุ้งและหมูยอ กรอบนอกนุ่มใน กินคู่กับน้ำจิ้มหวานเปรี้ยว",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.e5byhSnGxFubecJNr6ueLwHaE7&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ปอเปี๊ยะทอด",
        "category": "อาหารว่าง",
        "meal_period": "ของว่าง",
        "price": 50,
        "calories": 310,
        "spicy_level": "ไม่เผ็ด",
        "description": "ปอเปี๊ยะทอดไส้หมูและผัก กรอบร้อน ๆ เสิร์ฟกับน้ำจิ้มบ๊วยหวานติ๊บ",
        "image_url": "https://ts4.explicit.bing.net/th?id=OIP.iMJo2sPmwi8cTsxXy2JS1gHaMP&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวเหนียวมะม่วง",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 80,
        "calories": 420,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวเหนียวมูนหอมหวาน เสิร์ฟกับมะม่วงสุกสไลซ์และกะทิหวานมัน",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.P0k9nS-JBAmNwG7GNPs8jwHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ขนมถ้วย",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 45,
        "calories": 180,
        "spicy_level": "ไม่เผ็ด",
        "description": "ขนมถ้วยเนื้อเนียน หวานละมุน เสิร์ฟในถ้วยเล็ก ๆ กินง่าย",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.N4cdnN1ew4aBUtkl34ljcgHaJ4&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ขนมครก",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 35,
        "calories": 240,
        "spicy_level": "ไม่เผ็ด",
        "description": "ขนมครกหอมกะทิ ขอบกรอบ ในใจกลางนุ่มละมุน เหมาะกับกินเล่น",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.N5wsh-NDk6_FhxbBel4w0QHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "โรตีสายไหม",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 70,
        "calories": 400,
        "spicy_level": "ไม่เผ็ด",
        "description": "โรตีกรอบนอกนุ่มใน มาพร้อมสายไหมหวานฟู เหมาะกับกินกับชาเย็น",
        "image_url": "https://ts4.explicit.bing.net/th?id=OIP.f0KT2fRE79Uh0NOhHMWBsQHaFa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "บัวลอยเผือก",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 60,
        "calories": 310,
        "spicy_level": "ไม่เผ็ด",
        "description": "บัวลอยแป้งหนึบใส่เผือกหวานในน้ำกะทิหอมมัน",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.cCLcXm1PpRtt7WyF0lvB0AHaGL&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "เฉาก๊วยนมสด",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 55,
        "calories": 220,
        "spicy_level": "ไม่เผ็ด",
        "description": "เฉาก๊วยเนื้อนุ่มในนมสดหวานละมุน ผสมด้วยน้ำเชื่อมเล็กน้อย",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.OCW82WGkidfIn_U9eoCgeQHaNK&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "น้ำเต้าหู้เย็น",
        "category": "ของหวาน",
        "meal_period": "เช้า",
        "price": 40,
        "calories": 190,
        "spicy_level": "ไม่เผ็ด",
        "description": "น้ำเต้าหู้เย็นหอมหวาน เสิร์ฟพร้อมแปะก๊วยหรือเผือกตามสไตล์ไทย",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.DhXLIDg1bAGlcxCaDED7EwHaJ4&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ไก่ทอดหาดใหญ่",
        "category": "อาหารว่าง",
        "meal_period": "เย็น",
        "price": 90,
        "calories": 620,
        "spicy_level": "ไม่เผ็ด",
        "description": "ไก่ทอดนิ่มฉ่ำซอส หอมเครื่องเทศสูตรหาดใหญ่ กินกับน้ำจิ้มบ๊วย",
        "image_url": "https://ts3.explicit.bing.net/th?id=OIP.BK6rU18cEpxCOwJc6489UQHaFO&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ปลากะพงทอดราดพริก",
        "category": "อาหารทะเล",
        "meal_period": "เย็น",
        "price": 260,
        "calories": 520,
        "spicy_level": "ปานกลาง",
        "description": "ปลากะพงทอดกรอบราดด้วยซอสพริกหวานเปรี้ยว เผ็ดเล็กน้อย สดใหม่ทุกจาน",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.HFcwFtS-lX6s_UEcnroxhwHaFj&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ยำมันกุ้ง",
        "category": "อาหารไทย",
        "meal_period": "ทุกมื้อ",
        "price": 140,
        "calories": 360,
        "spicy_level": "เผ็ด",
        "description": "มันกุ้งผสมสมุนไพรสด เสิร์ฟกับผักเคียงและน้ำยำรสจี๊ดจ๊าด",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.TscfjPGuTGru8F9EhD2j8wHaJ4&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "หมูกรอบผัดพริกเกลือ",
        "category": "อาหารตามสั่ง",
        "meal_period": "กลางวัน",
        "price": 85,
        "calories": 580,
        "spicy_level": "ปานกลาง",
        "description": "หมูกรอบผัดกับพริกกระเทียม ในน้ำซอสหวานเค็ม หอมทั้งกระเทียมและพริกไทย",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.xQHTr-eHmZEffaO0MoDyCgHaFP&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวซอยไก่",
        "category": "เมนูเส้น",
        "meal_period": "เช้า",
        "price": 75,
        "calories": 530,
        "spicy_level": "น้อย",
        "description": "ซุปกะทิรสเข้มข้น เสิร์ฟพร้อมเส้นสปริงโรลกรอบและไก่ฉีก",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.bPh50G6yIuGf6axTxjJJLQHaF7&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "แกงจืดเต้าหู้หมูสับ",
        "category": "อาหารไทย",
        "meal_period": "กลางวัน",
        "price": 65,
        "calories": 180,
        "spicy_level": "ไม่เผ็ด",
        "description": "แกงจืดน้ำใสที่เต็มไปด้วยเต้าหู้หมูสับและผักสด ให้รสอ่อน ๆ สบายท้อง",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.dlkb7XVyKfh1cLIbdpO4xwHaLF&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวหน้าหมูหวาน",
        "category": "อาหารจานเดียว",
        "meal_period": "กลางวัน",
        "price": 65,
        "calories": 650,
        "spicy_level": "ไม่เผ็ด",
        "description": "หมูหวานเนื้อนุ่มราดบนข้าวสวยพร้อมแตงกวาและไข่ต้มเป็ด",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.yqseLiQ60T_eWTsaXWjcRgHaE8&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ผัดผักบุ้งไฟแดง",
        "category": "อาหารตามสั่ง",
        "meal_period": "ทุกมื้อ",
        "price": 50,
        "calories": 190,
        "spicy_level": "ไม่เผ็ด",
        "description": "ผักบุ้งไฟแดงผัดแบบชาววังรสเค็มหอม กระเทียมเจียวกรอบ เสิร์ฟร้อน ๆ",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.bYnjmDnwNfHBRBNwCEuVjAHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ต้มจืดผักกาดดองหมูสับ",
        "category": "อาหารไทย",
        "meal_period": "เย็น",
        "price": 60,
        "calories": 160,
        "spicy_level": "ไม่เผ็ด",
        "description": "น้ำซุปใสหวานนุ่ม ผักกาดดองและหมูสับให้รสเปรี้ยวเค็มเล็กน้อย คล่องคอ",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.-7d0R6mXRPGSycpNP_nLKAHaFj&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "กะเพรากุ้ง",
        "category": "อาหารตามสั่ง",
        "meal_period": "กลางวัน",
        "price": 95,
        "calories": 520,
        "spicy_level": "เผ็ด",
        "description": "กะเพรากุ้งตัวโตผัดแบบเผ็ดร้อน เสิร์ฟกับข้าวสวยร้อนและไข่ดาวเยิ้ม ๆ",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.JvhjCKhiJeB5xlXLYzGrhQHaFj&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวห่อใบบัว",
        "category": "อาหารไทย",
        "meal_period": "กลางวัน",
        "price": 110,
        "calories": 560,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวหอมมะลิผสมเครื่องไทยหอม ๆ ห่อใบบัวนึ่ง จัดเสิร์ฟอย่างสวยงาม",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.dL1z3Hya5QaPtz_0JYTrBwHaE8&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ส้มตำไทยปูม้า",
        "category": "อาหารอีสาน",
        "meal_period": "เย็น",
        "price": 80,
        "calories": 170,
        "spicy_level": "เผ็ด",
        "description": "ตำไทยรสกลมกล่อมใส่ปูม้าสดและถั่วลิสง กรอบเปรี้ยวหวานกำลังดี",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.qNx3GnuvMKWlsoEGMBfOdAHaFV&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวเม่า",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 55,
        "calories": 210,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวเม่าหวานนุ่มหอม เสิร์ฟพร้อมกะทิหวานและมะพร้าวคั่ว",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.T1SXNLZEdOzCPqUOPnyUJQHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ขนมตาล",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 45,
        "calories": 220,
        "spicy_level": "ไม่เผ็ด",
        "description": "ขนมตาลหอมนุ่ม รสกะทิละมุน เหมาะกับกินเพลิน ๆ",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.AgufZu-W19LTXLqivXQrxgHaEP&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ข้าวแช่",
        "category": "อาหารไทย",
        "meal_period": "กลางวัน",
        "price": 130,
        "calories": 330,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวสวยหอมมะลิในน้ำลอยดอกไม้ เสิร์ฟกับเครื่องเคียงไทยจัดเต็ม",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.XHznSobgW56oS0x3P5cz_QHaEI&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "แกงฮังเล",
        "category": "อาหารเหนือ",
        "meal_period": "เย็น",
        "price": 120,
        "calories": 520,
        "spicy_level": "น้อย",
        "description": "แกงหมูแบบล้านนา เคี่ยวเครื่องเทศจนเนื้อนุ่ม รสเค็มหวานอมเปรี้ยว",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.l_X_u2d7l5jkK1hngAFvJAHaE7&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "น้ำพริกอ่อง",
        "category": "อาหารเหนือ",
        "meal_period": "ทุกมื้อ",
        "price": 90,
        "calories": 280,
        "spicy_level": "ปานกลาง",
        "description": "น้ำพริกมะเขือเทศกับหมูสับรสกลมกล่อม เสิร์ฟพร้อมผักสดและแคบหมู",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.Kwmg8gZTskW9qu7eBSx7tQHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ไส้อั่ว",
        "category": "อาหารเหนือ",
        "meal_period": "ทุกมื้อ",
        "price": 100,
        "calories": 430,
        "spicy_level": "ปานกลาง",
        "description": "ไส้กรอกหมูย่างหอมสมุนไพรล้านนา รสเข้มข้น กินคู่ข้าวเหนียวร้อน ๆ",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.6pEuHsmkxa5ceH98FVgMTAHaEo&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ขนมจีนน้ำเงี้ยว",
        "category": "อาหารเหนือ",
        "meal_period": "กลางวัน",
        "price": 70,
        "calories": 410,
        "spicy_level": "ปานกลาง",
        "description": "ขนมจีนราดน้ำซุปมะเขือเทศเข้มข้น ใส่หมูสับและดอกงิ้ว",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP._XVv2zvJeqfRW0j92yOP8QHaE8&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "หมูฮ้อง",
        "category": "อาหารใต้",
        "meal_period": "เย็น",
        "price": 130,
        "calories": 650,
        "spicy_level": "ไม่เผ็ด",
        "description": "หมูสามชั้นตุ๋นซีอิ๊วและเครื่องเทศจนเปื่อยนุ่ม รสหวานเค็มหอมพริกไทย",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.PFxCySbvZP3lgGIlhKUPVwHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "แกงไตปลา",
        "category": "อาหารใต้",
        "meal_period": "เย็น",
        "price": 90,
        "calories": 240,
        "spicy_level": "เผ็ดมาก",
        "description": "แกงใต้รสเข้มข้นจัดจ้าน ใส่ปลาและผักหลายชนิด กินคู่ข้าวสวยเข้ากันดี",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.XLxiXdLYxptji8RHgoVz6wHaD4&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "คั่วกลิ้งหมู",
        "category": "อาหารใต้",
        "meal_period": "ทุกมื้อ",
        "price": 85,
        "calories": 390,
        "spicy_level": "เผ็ดมาก",
        "description": "หมูสับคั่วพริกแกงใต้จนแห้ง หอมใบมะกรูดและเครื่องเทศรสจัด",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.RBaTwzGiGNdM6vJT4n7afgHaDp&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "สะตอผัดกุ้ง",
        "category": "อาหารใต้",
        "meal_period": "เย็น",
        "price": 140,
        "calories": 420,
        "spicy_level": "เผ็ด",
        "description": "สะตอกรอบผัดกุ้งสดกับพริกแกงใต้ กลิ่นหอมเฉพาะตัวและรสจัดจ้าน",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.OsNI25cZFmf065-9qlfQ_wHaEK&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ใบเหลียงผัดไข่",
        "category": "อาหารใต้",
        "meal_period": "ทุกมื้อ",
        "price": 80,
        "calories": 260,
        "spicy_level": "ไม่เผ็ด",
        "description": "ใบเหลียงอ่อนผัดไข่นุ่ม รสหวานธรรมชาติ หอมกระเทียมและน้ำมันหอย",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.NI_org0-a3cf6hHDd3jrZAHaEI&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ข้าวหมกไก่",
        "category": "อาหารจานเดียว",
        "meal_period": "กลางวัน",
        "price": 70,
        "calories": 610,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวหอมเครื่องเทศสีเหลืองกับไก่นุ่ม เสิร์ฟพร้อมน้ำจิ้มและซุปใส",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.9KB38qMMEtY7e4-60D6UnwHaEK&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวหน้าเป็ด",
        "category": "อาหารจานเดียว",
        "meal_period": "กลางวัน",
        "price": 80,
        "calories": 680,
        "spicy_level": "ไม่เผ็ด",
        "description": "เป็ดย่างหนังหอมเนื้อนุ่ม ราดน้ำซอสหวานเค็มบนข้าวสวยร้อน ๆ",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.hTN1GDYasVTM_8Q_ybNSTQHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ราดหน้าหมู",
        "category": "เมนูเส้น",
        "meal_period": "ทุกมื้อ",
        "price": 65,
        "calories": 540,
        "spicy_level": "ไม่เผ็ด",
        "description": "เส้นใหญ่หอมกระทะราดน้ำข้น ใส่หมูนุ่มและคะน้ากรอบ",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.NZCWwRlHGMtSNbzCgNmIJwHaHa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "สุกี้น้ำทะเล",
        "category": "เมนูเส้น",
        "meal_period": "เย็น",
        "price": 95,
        "calories": 390,
        "spicy_level": "เลือกได้",
        "description": "วุ้นเส้นต้มกับอาหารทะเล ไข่ และผักในน้ำซุปร้อน เสิร์ฟคู่น้ำจิ้มสุกี้",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.Kc8AP2hOGiakCGbdpwFU-gHaGg&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ก๋วยจั๊บน้ำข้น",
        "category": "เมนูเส้น",
        "meal_period": "กลางวัน",
        "price": 65,
        "calories": 510,
        "spicy_level": "ไม่เผ็ด",
        "description": "เส้นก๋วยจั๊บม้วนในน้ำพะโล้เข้มข้น พร้อมหมูกรอบ ไข่ และเครื่องใน",
        "image_url": "https://ts1.explicit.bing.net/th?id=OIP.ywPQ1XqmUEWLUGjStjl7zQHaLT&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ข้าวต้มปลา",
        "category": "อาหารจานเดียว",
        "meal_period": "เช้า",
        "price": 75,
        "calories": 330,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวต้มร้อนกับเนื้อปลาสดและน้ำซุปใส หอมขิงขึ้นฉ่าย สบายท้อง",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.G3zcYpfyQghj-5WgH-WOXgHaE8&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ทอดมันปลา",
        "category": "อาหารว่าง",
        "meal_period": "ของว่าง",
        "price": 70,
        "calories": 340,
        "spicy_level": "ปานกลาง",
        "description": "ทอดมันปลาเนื้อเด้งหอมพริกแกงและใบมะกรูด เสิร์ฟกับอาจาด",
        "image_url": "https://ts3.explicit.bing.net/th?id=OIP.ISFMxW2xFfdT64cc_RFFYgHaMU&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "หอยทอด",
        "category": "อาหารจานเดียว",
        "meal_period": "เย็น",
        "price": 85,
        "calories": 620,
        "spicy_level": "ไม่เผ็ด",
        "description": "แป้งทอดกรอบนอกนุ่มใน ใส่หอยแมลงภู่และไข่ เสิร์ฟบนถั่วงอกผัด",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.lO6yWE7n63P9wjyQi8qHEwHaFa&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "ยำคอหมูย่าง",
        "category": "อาหารอีสาน",
        "meal_period": "เย็น",
        "price": 110,
        "calories": 430,
        "spicy_level": "เผ็ด",
        "description": "คอหมูย่างหอมถ่านคลุกน้ำยำรสแซ่บ พร้อมหอมแดงและสมุนไพรสด",
        "image_url": "https://ts4.mm.bing.net/th?id=OIP.Q2gCad5Rw-cjmPUE-aPx5gHaFl&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "พล่ากุ้ง",
        "category": "อาหารไทย",
        "meal_period": "เย็น",
        "price": 130,
        "calories": 260,
        "spicy_level": "เผ็ด",
        "description": "กุ้งลวกคลุกตะไคร้ หอมแดง และน้ำยำเปรี้ยวเผ็ด หอมสมุนไพรสด",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.mpvEKvJn85TxPXTVCqRPyQHaE8&pid=15.1",
        "is_vegetarian": 0,
    },
    {
        "name": "เมี่ยงคำ",
        "category": "อาหารว่าง",
        "meal_period": "ของว่าง",
        "price": 90,
        "calories": 230,
        "spicy_level": "น้อย",
        "description": "ใบชะพลูห่อเครื่องสมุนไพร มะพร้าวคั่ว และน้ำเมี่ยงรสหวานเค็ม",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.a4RW-6xQED1T-V2ntEpkqQHaJ4&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "กล้วยบวชชี",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 45,
        "calories": 280,
        "spicy_level": "ไม่เผ็ด",
        "description": "กล้วยน้ำว้าต้มในกะทิหวานเค็ม เนื้อนุ่มและหอมใบเตย",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.YfkZ3eFW9NtzQjbPdC4aCgHaKK&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ทับทิมกรอบ",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 55,
        "calories": 310,
        "spicy_level": "ไม่เผ็ด",
        "description": "แห้วเคลือบแป้งสีสดกรุบกรอบ เสิร์ฟในน้ำกะทิหอมและน้ำแข็งเย็น",
        "image_url": "https://ts2.mm.bing.net/th?id=OIP.FywDGe1YejJDXB06CghXGwHaFj&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ลอดช่องน้ำกะทิ",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 45,
        "calories": 290,
        "spicy_level": "ไม่เผ็ด",
        "description": "ลอดช่องใบเตยเหนียวนุ่มในน้ำกะทิหวานมันและน้ำแข็งบด",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP._yegdXxB978nHkoFuLtykAHaG5&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "สังขยาฟักทอง",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 60,
        "calories": 330,
        "spicy_level": "ไม่เผ็ด",
        "description": "ฟักทองเนื้อนุ่มนึ่งกับสังขยาไข่กะทิ หอมหวานและเนื้อเนียน",
        "image_url": "https://ts1.mm.bing.net/th?id=OIP.nNieCaneBDqPRuUInlvAawHaKr&pid=15.1",
        "is_vegetarian": 1,
    },
    {
        "name": "ข้าวเหนียวทุเรียน",
        "category": "ของหวาน",
        "meal_period": "ของว่าง",
        "price": 100,
        "calories": 520,
        "spicy_level": "ไม่เผ็ด",
        "description": "ข้าวเหนียวมูนราดน้ำกะทิทุเรียนสุก หอมหวานมันสำหรับคนรักทุเรียน",
        "image_url": "https://ts3.mm.bing.net/th?id=OIP.dIcuVVR0OahZ12EdvLn5CAHaHa&pid=15.1",
        "is_vegetarian": 1,
    },
]


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = await aiosqlite.connect(self.path)
        self.connection.row_factory = aiosqlite.Row
        await self.connection.execute("PRAGMA foreign_keys = ON")
        await self.connection.execute("PRAGMA journal_mode = WAL")
        await self.connection.commit()

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
            self.connection = None

    @property
    def db(self) -> aiosqlite.Connection:
        if self.connection is None:
            raise RuntimeError("Database has not been connected")
        return self.connection

    async def initialize(self) -> None:
        await self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS foods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                category TEXT NOT NULL,
                meal_period TEXT NOT NULL DEFAULT 'ทุกมื้อ',
                price INTEGER NOT NULL CHECK(price >= 0),
                calories INTEGER NOT NULL DEFAULT 0 CHECK(calories >= 0),
                spicy_level TEXT NOT NULL DEFAULT 'ไม่เผ็ด',
                description TEXT NOT NULL DEFAULT '',
                image_url TEXT NOT NULL DEFAULT '',
                is_vegetarian INTEGER NOT NULL DEFAULT 0 CHECK(is_vegetarian IN (0, 1)),
                is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER NOT NULL,
                food_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (user_id, food_id),
                FOREIGN KEY (food_id) REFERENCES foods(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS random_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                food_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (food_id) REFERENCES foods(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_foods_active ON foods(is_active);
            CREATE INDEX IF NOT EXISTS idx_foods_category ON foods(category);
            CREATE INDEX IF NOT EXISTS idx_history_user ON random_history(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_history_food ON random_history(food_id);
            """
        )
        await self.db.commit()
        await self.seed_missing_foods()

    async def seed_missing_foods(self) -> int:
        added = 0
        for food in SEED_FOODS:
            name = food["name"]
            expected_image = _image_url_for_food_name(name)

            # prefer seed image if provided
            seed_image = str(food.get("image_url") or "").strip()
            image_to_use: str | None = seed_image if seed_image.lower().startswith("http") else None

            # attempt Google image lookup when seed has no usable image
            if not image_to_use:
                try:
                    fetched = await fetch_first_image_url(name)
                    if fetched:
                        image_to_use = fetched
                except Exception:
                    logging.exception("Failed to fetch image from Google for %s", name)

            # fallback to name-derived Unsplash search
            if not image_to_use:
                image_to_use = expected_image

            food_data = {**food, "image_url": image_to_use}
            if await self.add_food(**food_data, ignore_existing=True):
                added += 1
            else:
                existing = await self.get_food_by_name(name)
                if existing is not None:
                    existing_image = str(existing.get("image_url") or "").strip()
                    if not existing_image or not existing_image.lower().startswith("http"):
                        await self.update_food(existing["id"], image_url=image_to_use)
        return added

    async def add_food(
        self,
        *,
        name: str,
        category: str,
        meal_period: str,
        price: int,
        calories: int,
        spicy_level: str,
        description: str,
        image_url: str,
        is_vegetarian: bool | int,
        ignore_existing: bool = False,
    ) -> bool:
        image_url = image_url.strip()
        if not image_url:
            image_url = _image_url_for_food_name(name)

        now = _utc_now()
        sql = """
            INSERT {conflict} INTO foods (
                name, category, meal_period, price, calories, spicy_level,
                description, image_url, is_vegetarian, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """.format(conflict="OR IGNORE" if ignore_existing else "")
        cursor = await self.db.execute(
            sql,
            (
                name.strip(),
                category.strip(),
                meal_period.strip(),
                price,
                calories,
                spicy_level.strip(),
                description.strip(),
                image_url.strip(),
                int(bool(is_vegetarian)),
                now,
                now,
            ),
        )
        await self.db.commit()
        return cursor.rowcount > 0

    async def update_food(self, food_id: int, **changes: Any) -> bool:
        allowed = {
            "name",
            "category",
            "meal_period",
            "price",
            "calories",
            "spicy_level",
            "description",
            "image_url",
            "is_vegetarian",
            "is_active",
        }
        clean_changes = {key: value for key, value in changes.items() if key in allowed and value is not None}
        if not clean_changes:
            return False

        if "is_vegetarian" in clean_changes:
            clean_changes["is_vegetarian"] = int(bool(clean_changes["is_vegetarian"]))
        if "is_active" in clean_changes:
            clean_changes["is_active"] = int(bool(clean_changes["is_active"]))

        clean_changes["updated_at"] = _utc_now()
        assignments = ", ".join(f"{column} = ?" for column in clean_changes)
        values = [clean_changes[column] for column in clean_changes]
        values.append(food_id)

        cursor = await self.db.execute(f"UPDATE foods SET {assignments} WHERE id = ?", values)
        await self.db.commit()
        return cursor.rowcount > 0

    async def delete_food(self, food_id: int) -> bool:
        cursor = await self.db.execute("DELETE FROM foods WHERE id = ?", (food_id,))
        await self.db.commit()
        return cursor.rowcount > 0

    async def toggle_food_active(self, food_id: int) -> dict[str, Any] | None:
        food = await self.get_food(food_id)
        if food is None:
            return None
        await self.update_food(food_id, is_active=not bool(food["is_active"]))
        return await self.get_food(food_id)

    async def get_food(self, food_id: int) -> dict[str, Any] | None:
        cursor = await self.db.execute("SELECT * FROM foods WHERE id = ?", (food_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def get_food_by_name(self, name: str) -> dict[str, Any] | None:
        cursor = await self.db.execute(
            "SELECT * FROM foods WHERE name = ? COLLATE NOCASE",
            (name.strip(),),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def random_food(
        self,
        *,
        category: str | None = None,
        meal_period: str | None = None,
        max_price: int | None = None,
        vegetarian: bool | None = None,
        spicy_level: str | None = None,
        exclude_id: int | None = None,
    ) -> dict[str, Any] | None:
        clauses = ["is_active = 1"]
        values: list[Any] = []

        if category:
            clauses.append("category = ? COLLATE NOCASE")
            values.append(category)
        if meal_period and meal_period != "ทุกมื้อ":
            clauses.append("(meal_period = ? COLLATE NOCASE OR meal_period = 'ทุกมื้อ')")
            values.append(meal_period)
        if max_price is not None:
            clauses.append("price <= ?")
            values.append(max_price)
        if vegetarian is not None:
            clauses.append("is_vegetarian = ?")
            values.append(int(vegetarian))
        if spicy_level:
            clauses.append("spicy_level = ? COLLATE NOCASE")
            values.append(spicy_level)
        if exclude_id is not None:
            clauses.append("id != ?")
            values.append(exclude_id)

        where = " AND ".join(clauses)
        cursor = await self.db.execute(f"SELECT * FROM foods WHERE {where} ORDER BY RANDOM() LIMIT 1", values)
        row = await cursor.fetchone()

        if row is None and exclude_id is not None:
            return await self.random_food(
                category=category,
                meal_period=meal_period,
                max_price=max_price,
                vegetarian=vegetarian,
                spicy_level=spicy_level,
                exclude_id=None,
            )
        return dict(row) if row else None

    async def search_foods(self, keyword: str, *, active_only: bool = True) -> list[dict[str, Any]]:
        clauses = ["(name LIKE ? OR category LIKE ? OR description LIKE ?)"]
        values: list[Any] = [f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"]
        if active_only:
            clauses.append("is_active = 1")
        cursor = await self.db.execute(
            f"SELECT * FROM foods WHERE {' AND '.join(clauses)} ORDER BY category, name",
            values,
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def list_foods(self, *, active_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM foods"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY category, name"
        cursor = await self.db.execute(sql)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def get_categories(self) -> list[str]:
        cursor = await self.db.execute(
            "SELECT DISTINCT category FROM foods WHERE is_active = 1 ORDER BY category"
        )
        rows = await cursor.fetchall()
        return [str(row["category"]) for row in rows]

    async def record_random(self, user_id: int, food_id: int) -> None:
        await self.db.execute(
            "INSERT INTO random_history(user_id, food_id, created_at) VALUES (?, ?, ?)",
            (user_id, food_id, _utc_now()),
        )
        await self.db.commit()

    async def get_user_history(self, user_id: int, *, limit: int = 10) -> list[dict[str, Any]]:
        cursor = await self.db.execute(
            """
            SELECT foods.*, random_history.created_at AS randomized_at
            FROM random_history
            INNER JOIN foods ON foods.id = random_history.food_id
            WHERE random_history.user_id = ?
            ORDER BY random_history.id DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def toggle_favorite(self, user_id: int, food_id: int) -> bool:
        cursor = await self.db.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND food_id = ?",
            (user_id, food_id),
        )
        exists = await cursor.fetchone()
        if exists:
            await self.db.execute(
                "DELETE FROM favorites WHERE user_id = ? AND food_id = ?",
                (user_id, food_id),
            )
            await self.db.commit()
            return False

        await self.db.execute(
            "INSERT INTO favorites(user_id, food_id, created_at) VALUES (?, ?, ?)",
            (user_id, food_id, _utc_now()),
        )
        await self.db.commit()
        return True

    async def get_user_favorites(self, user_id: int) -> list[dict[str, Any]]:
        cursor = await self.db.execute(
            """
            SELECT foods.*, favorites.created_at AS favorited_at
            FROM favorites
            INNER JOIN foods ON foods.id = favorites.food_id
            WHERE favorites.user_id = ?
            ORDER BY favorites.created_at DESC
            """,
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def top_foods(self, *, limit: int = 10) -> list[dict[str, Any]]:
        cursor = await self.db.execute(
            """
            SELECT foods.*, COUNT(random_history.id) AS random_count
            FROM foods
            LEFT JOIN random_history ON random_history.food_id = foods.id
            WHERE foods.is_active = 1
            GROUP BY foods.id
            ORDER BY random_count DESC, foods.name ASC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def stats(self) -> dict[str, int]:
        food_cursor = await self.db.execute("SELECT COUNT(*) AS total FROM foods")
        active_cursor = await self.db.execute("SELECT COUNT(*) AS total FROM foods WHERE is_active = 1")
        history_cursor = await self.db.execute("SELECT COUNT(*) AS total FROM random_history")
        favorites_cursor = await self.db.execute("SELECT COUNT(*) AS total FROM favorites")
        return {
            "foods": int((await food_cursor.fetchone())["total"]),
            "active_foods": int((await active_cursor.fetchone())["total"]),
            "randoms": int((await history_cursor.fetchone())["total"]),
            "favorites": int((await favorites_cursor.fetchone())["total"]),
        }


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
