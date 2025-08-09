# -*- coding: utf-8 -*-
"""
🔥 FG CLAN Bot - نسخة الاستضافة المحسنة 🔥
نسخة محسنة للعمل على الاستضافة السحابية 24/7
"""

import os
import sys
import asyncio
import logging
from datetime import datetime

# إعداد المتغيرات البيئية
from dotenv import load_dotenv
load_dotenv()

# استيراد البوت الأساسي
try:
    # تحديد مسار ffmpeg للاستضافة السحابية
    if not os.path.exists('ffmpeg.exe'):
        # في حالة الاستضافة السحابية، استخدم ffmpeg من النظام
        import discord
        discord.FFmpegPCMAudio.executable = 'ffmpeg'
        print("[HOSTING] استخدام ffmpeg من النظام")
    
    # استيراد البوت
    from main_prefix import bot, BOT_TOKEN
    
except ImportError as e:
    print(f"[ERROR] خطأ في استيراد البوت: {e}")
    sys.exit(1)

# إعداد نظام السجلات للاستضافة
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)  # فقط stdout للاستضافة السحابية
    ]
)

async def main():
    """الدالة الرئيسية لتشغيل البوت على الاستضافة"""
    try:
        print("🔥 بدء تشغيل FG CLAN Bot على الاستضافة 🔥")
        print(f"📅 التاريخ: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"🐍 Python: {sys.version}")
        print("🌐 البيئة: استضافة سحابية")
        
        # التحقق من وجود التوكن
        if not BOT_TOKEN or BOT_TOKEN == "YOUR_ACTUAL_BOT_TOKEN_HERE":
            print("❌ خطأ: لم يتم تعيين BOT_TOKEN")
            print("💡 تأكد من إضافة التوكن في متغيرات البيئة")
            return
        
        print("✅ تم العثور على التوكن")
        print("🚀 بدء تشغيل البوت...")
        
        # تشغيل البوت
        async with bot:
            await bot.start(BOT_TOKEN)
            
    except KeyboardInterrupt:
        print("🛑 تم إيقاف البوت يدوياً")
    except Exception as e:
        print(f"❌ خطأ في تشغيل البوت: {e}")
        logging.error(f"خطأ في التشغيل: {e}")
    finally:
        print("🔚 انتهى تشغيل البوت")

if __name__ == "__main__":
    # تشغيل البوت
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("🛑 تم إيقاف البوت")
    except Exception as e:
        print(f"❌ خطأ نهائي: {e}")
