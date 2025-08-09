# -*- coding: utf-8 -*-
import discord
from discord.ext import commands, tasks
import json
import os
import random
import string
from datetime import datetime
import asyncio
import sys
import yt_dlp as youtube_dl
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials

# استيراد ملف التكوين
try:
    from config import BOT_TOKEN, ROLES, CHANNELS, BOT_SETTINGS
except ImportError:
    print("[ERROR] لم يتم العثور على ملف config.py! يرجى إنشاؤه أولاً.")
    BOT_TOKEN = "YOUR_ACTUAL_BOT_TOKEN_HERE"
    ROLES = {}
    CHANNELS = {}
    BOT_SETTINGS = {'COMMAND_PREFIX': '!', 'EMBED_COLOR': 0x00ff00}

# إعداد ترميز UTF-8 لـ Windows
if sys.platform.startswith('win'):
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# إعدادات نظام الأغاني
ytdl_format_options = {
    'format': 'bestaudio/best',
    'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
    'extract_flat': False,
}

ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}

# إنشاء كائن yt-dlp
ytdl = youtube_dl.YoutubeDL(ytdl_format_options)

# إعدادات Spotify
SPOTIFY_CLIENT_ID = None
SPOTIFY_CLIENT_SECRET = None
SPOTIFY_ENABLED = False
spotify = None

# إعداد البوت
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix=BOT_SETTINGS.get('COMMAND_PREFIX', '!'), intents=intents, help_command=None)

# متغيرات البيانات
player_cards = {}
warnings = {}
train_reminder_settings = {}
last_reminder_date = None
teams_data = {}

# متغيرات الخط التلقائي الجديد
auto_channels = set()
auto_message_queue = []

# متغيرات الأدوار
frames_roles = {
    60: 1203378742202732625,   # رول 60 فريم
    90: 1203378742202732625,   # رول 90 فريم
    120: 1203378742202732625,  # رول 120 فريم
    144: 1203378742202732625   # رول 144 فريم
}

position_roles = {
    'igl': 1203378742202732625,      # رول IGL
    'fragger': 1203378742202732625,  # رول Fragger
    'support': 1203378742202732625,  # رول Support
    'flanker': 1203378742202732625,  # رول Flanker
    'sniper': 1203378742202732625,   # رول Sniper
    'anchor': 1203378742202732625    # رول Anchor
}

# دوال حفظ وتحميل البيانات
def load_player_cards():
    global player_cards
    try:
        if os.path.exists('player_cards.json'):
            with open('player_cards.json', 'r', encoding='utf-8') as f:
                player_cards = json.load(f)
        else:
            player_cards = {}
    except Exception as e:
        print(f"خطأ في تحميل بطاقات اللاعبين: {e}")
        player_cards = {}

def save_player_cards():
    try:
        with open('player_cards.json', 'w', encoding='utf-8') as f:
            json.dump(player_cards, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"خطأ في حفظ بطاقات اللاعبين: {e}")

def load_warnings():
    global warnings
    try:
        if os.path.exists('warnings.json'):
            with open('warnings.json', 'r', encoding='utf-8') as f:
                data = json.load(f)
                warnings = data.get('warnings', {})
        else:
            warnings = {}
    except Exception as e:
        print(f"خطأ في تحميل التحذيرات: {e}")
        warnings = {}

def save_warnings():
    try:
        with open('warnings.json', 'w', encoding='utf-8') as f:
            json.dump({'warnings': warnings}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"خطأ في حفظ التحذيرات: {e}")



def load_teams():
    global teams_data
    try:
        if os.path.exists('teams.json'):
            with open('teams.json', 'r', encoding='utf-8') as f:
                teams_data = json.load(f)
        else:
            teams_data = {}
    except Exception as e:
        print(f"خطأ في تحميل بيانات الفرق: {e}")
        teams_data = {}

def save_teams():
    try:
        with open('teams.json', 'w', encoding='utf-8') as f:
            json.dump(teams_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"خطأ في حفظ الفرق: {e}")

def load_auto_channels():
    """تحميل قنوات الخط التلقائي"""
    try:
        if os.path.exists('auto_channels.json'):
            with open('auto_channels.json', 'r', encoding='utf-8') as f:
                data = json.load(f)
                return set(data.get('channels', []))
        else:
            return set()
    except Exception as e:
        print(f"خطأ في تحميل قنوات الخط التلقائي: {e}")
        return set()

def save_auto_channels():
    """حفظ قنوات الخط التلقائي"""
    try:
        with open('auto_channels.json', 'w', encoding='utf-8') as f:
            json.dump({'channels': list(auto_channels)}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"خطأ في حفظ قنوات الخط التلقائي: {e}")

def generate_player_id():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

# كلاس Select Menu للمراكز
class RoleSelectMenu(discord.ui.Select):
    def __init__(self, player_data):
        self.player_data = player_data
        
        options = [
            discord.SelectOption(
                label="IGL (In-Game Leader)",
                value="IGL",
                description="قائد الفريق في اللعبة",
                emoji="👑"
            ),
            discord.SelectOption(
                label="Fragger",
                value="Fragger",
                description="المهاجم الأساسي",
                emoji="⚔️"
            ),
            discord.SelectOption(
                label="Support",
                value="Support",
                description="اللاعب الداعم",
                emoji="🛡️"
            ),
            discord.SelectOption(
                label="Flanker",
                value="Flanker",
                description="المهاجم الجانبي",
                emoji="🏃"
            ),
            discord.SelectOption(
                label="Sniper",
                value="Sniper",
                description="القناص",
                emoji="🎯"
            ),
            discord.SelectOption(
                label="Anchor",
                value="Anchor",
                description="المدافع الثابت",
                emoji="⚓"
            )
        ]
        
        super().__init__(
            placeholder="اختر مراكزك في السكرمات (يمكن اختيار أكثر من مركز)...",
            min_values=1,
            max_values=len(options),
            options=options
        )
    
    async def callback(self, interaction: discord.Interaction):
        selected_roles = ", ".join(self.values)
        self.player_data['team_roles'] = selected_roles
        
        # إنشاء البطاقة بعد اختيار المراكز
        await self.create_player_card(interaction)
    
    async def create_player_card(self, interaction: discord.Interaction):
        try:
            user_id = str(interaction.user.id)
            player_id = generate_player_id()
            
            # تقسيم الجهاز والفريمات
            device_frames_parts = self.player_data['device_frames'].split()
            if len(device_frames_parts) >= 2:
                device = device_frames_parts[0]
                frames = ''.join(filter(str.isdigit, ' '.join(device_frames_parts[1:])))
            else:
                device = self.player_data['device_frames']
                frames = "60"
            
            # إنشاء بيانات البطاقة
            card_data = {
                'player_id': player_id,
                'name': self.player_data['name'],
                'game_id': self.player_data['game_id'],
                'age': self.player_data['age'],
                'device': device,
                'frames': frames,
                'team_role': self.player_data['team_roles'],  # المراكز المتعددة
                'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'discord_id': user_id
            }
            
            # حفظ البطاقة
            player_cards[user_id] = card_data
            save_player_cards()
            
            # إنشاء Embed للبطاقة الجديدة
            embed = discord.Embed(
                title="✅ تم إنشاء بطاقة اللاعب بنجاح!",
                color=0x00ff00
            )
            embed.add_field(name="🆔 معرف اللاعب", value=f"`{player_id}`", inline=True)
            embed.add_field(name="👤 الاسم", value=card_data['name'], inline=True)
            embed.add_field(name="🎮 ID اللعبة", value=card_data['game_id'], inline=True)
            embed.add_field(name="🎂 العمر", value=f"{card_data['age']} سنة", inline=True)
            embed.add_field(name="📱 الجهاز", value=device, inline=True)
            embed.add_field(name="🖥️ الفريمات", value=f"{frames} FPS", inline=True)
            embed.add_field(name="⚔️ المراكز", value=self.player_data['team_roles'], inline=False)
            embed.add_field(name="📅 تاريخ الإنشاء", value=card_data['created_at'].split(' ')[0], inline=True)
            
            embed.set_footer(text="FG CLAN Discord Bot • Player Card System")
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            
            await interaction.response.edit_message(
                content=None,
                embed=embed,
                view=None
            )
            
            # إرسال رسالة تهنئة خاصة للعضو الجديد
            await send_clan_welcome_dm(interaction.user, player_id)
            
            print(f"[PLAYER_CARD] تم إنشاء بطاقة جديدة للاعب {interaction.user.display_name} - ID: {player_id}")
            
        except Exception as e:
            await interaction.response.send_message(f"❌ حدث خطأ أثناء إنشاء البطاقة: {e}", ephemeral=True)
            print(f"[ERROR] خطأ في إنشاء بطاقة اللاعب: {e}")

# كلاس View للمراكز
class RoleSelectionView(discord.ui.View):
    def __init__(self, player_data):
        super().__init__(timeout=300)
        self.add_item(RoleSelectMenu(player_data))

# كلاسات الخط التلقائي الجديد
class ChannelSelectMenu(discord.ui.Select):
    def __init__(self, guild):
        self.guild = guild
        
        # الحصول على جميع القنوات النصية
        text_channels = [channel for channel in guild.text_channels if channel.permissions_for(guild.me).send_messages]
        
        options = []
        for channel in text_channels:
            options.append(
                discord.SelectOption(
                    label=f"#{channel.name}",
                    value=str(channel.id),
                    description=f"قناة: {channel.name}",
                    emoji="📢"
                )
            )
        
        super().__init__(
            placeholder="اختر القنوات التي تريد إرسال الخط إليها...",
            min_values=1,
            max_values=len(options),
            options=options
        )
    
    async def callback(self, interaction: discord.Interaction):
        selected_channels = self.values
        
        # إضافة القنوات المختارة للخط التلقائي
        for channel_id in selected_channels:
            auto_channels.add(int(channel_id))
        
        save_auto_channels()
        
        # إنشاء قائمة القنوات المختارة
        channels_list = []
        for channel_id in selected_channels:
            channel = self.guild.get_channel(int(channel_id))
            if channel:
                channels_list.append(f"📍 {channel.mention}")
        
        embed = discord.Embed(
            title="✅ تم تفعيل الخط التلقائي!",
            description=f"تم إضافة **{len(selected_channels)}** قناة للخط التلقائي",
            color=0x00ff00
        )
        embed.add_field(
            name="📢 القنوات المختارة",
            value="\n".join(channels_list),
            inline=False
        )
        embed.add_field(
            name="💡 كيفية الاستخدام",
            value="استخدم `!ارسال <رسالتك>` لإرسال رسالة لجميع القنوات المختارة",
            inline=False
        )
        embed.add_field(
            name="👮 إدارة الأعضاء",
            value="`!ban [@عضو] [سبب]` - حظر عضو\n`!kick [@عضو] [سبب]` - طرد عضو\n`!mute [@عضو] [وقت] [سبب]` - كتم عضو\n`!unmute [@عضو]` - إلغاء كتم عضو\n`!warn [@عضو] [سبب]` - إعطاء تحذير\n`!nickname [@عضو] [لقب]` - تغيير لقب عضو",
            inline=False
        )
        embed.add_field(
            name="🎭 إدارة الأدوار",
            value="`!addrole [@عضو] [دور]` - إضافة دور لعضو\n`!removerole [@عضو] [دور]` - إزالة دور من عضو\n`!roles [@عضو]` - عرض أدوار عضو أو السيرفر",
            inline=False
        )
        embed.add_field(
            name="💬 إدارة الرسائل والقنوات",
            value="`!clear [عدد]` - حذف رسائل\n`!say [رسالة]` - جعل البوت يقول رسالة\n`!embed [عنوان] [وصف]` - إنشاء embed\n`!lock [#قناة]` - قفل قناة\n`!unlock [#قناة]` - إلغاء قفل قناة\n`!slowmode [ثواني]` - تفعيل الوضع البطيء",
            inline=False
        )
        embed.set_footer(text="FG CLAN Discord Bot • Auto Line System")
        
        await interaction.response.edit_message(embed=embed, view=None)

class ChannelSelectionView(discord.ui.View):
    def __init__(self, guild):
        super().__init__(timeout=300)
        self.add_item(ChannelSelectMenu(guild))

# كلاس Modal إنشاء بطاقة اللاعب (الخطوة الأولى)
class CreatePlayerCardModal(discord.ui.Modal, title='إنشاء بطاقة لاعب جديدة'):
    def __init__(self):
        super().__init__()
        
        self.player_name = discord.ui.TextInput(
            label="1️⃣ اسمك",
            placeholder="أدخل اسمك الحقيقي...",
            required=True,
            max_length=50
        )
        
        self.game_id = discord.ui.TextInput(
            label="2️⃣ ID الخاص بك في اللعبة",
            placeholder="أدخل id الخاص بك في اللعبة...",
            required=True,
            max_length=50
        )
        
        self.age = discord.ui.TextInput(
            label="3️⃣ عمرك",
            placeholder="أدخل عمرك (رقم فقط)...",
            required=True,
            max_length=3
        )
        
        self.device_frames = discord.ui.TextInput(
            label="4️⃣ نوع جهازك وكام فريم",
            placeholder="مثال: PC 120 أو Mobile 60",
            required=True,
            max_length=30
        )
        
        self.add_item(self.player_name)
        self.add_item(self.game_id)
        self.add_item(self.age)
        self.add_item(self.device_frames)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            # التحقق من صحة العمر
            try:
                age_value = int(self.age.value)
                if age_value < 14 or age_value > 50:
                    await interaction.response.send_message("❌ العمر يجب أن يكون بين 14 و 50 سنة!", ephemeral=True)
                    return
            except ValueError:
                await interaction.response.send_message("❌ العمر يجب أن يكون رقماً صحيحاً!", ephemeral=True)
                return

            # تحليل نوع الجهاز والفريمات
            device_frames_parts = self.device_frames.value.split()
            if len(device_frames_parts) < 2:
                await interaction.response.send_message("❌ يجب إدخال نوع الجهاز والفريمات معاً (مثال: PC 120)!", ephemeral=True)
                return
            
            try:
                device_value = device_frames_parts[0]
                frames_value = int(device_frames_parts[1])
                if frames_value < 30 or frames_value > 240:
                    await interaction.response.send_message("❌ الفريمات يجب أن تكون بين 40 و 140!", ephemeral=True)
                    return
            except ValueError:
                await interaction.response.send_message("❌ الفريمات يجب أن تكون رقماً صحيحاً!", ephemeral=True)
                return

            user_id = str(interaction.user.id)
            
            # التحقق من وجود بطاقة سابقة
            if user_id in player_cards:
                await interaction.response.send_message("❌ لديك بطاقة لاعب بالفعل! استخدم `!deletecard` لحذفها أولاً.", ephemeral=True)
                return

            # تجميع بيانات اللاعب وعرض قائمة المراكز
            player_data = {
                'name': self.player_name.value,
                'game_id': self.game_id.value,
                'age': str(age_value),
                'device_frames': self.device_frames.value
            }
            
            # عرض قائمة المراكز للاختيار
            embed = discord.Embed(
                title="⚔️ اختر مراكزك في السكرمات",
                description="يمكنك اختيار أكثر من مركز واحد 🎯",
                color=0x0099ff
            )
            embed.add_field(name="👤 الاسم", value=player_data['name'], inline=True)
            embed.add_field(name="🎮 ID اللعبة", value=player_data['game_id'], inline=True)
            embed.add_field(name="🎂 العمر", value=f"{age_value} سنة", inline=True)
            embed.add_field(name="📱 الجهاز", value=device_value, inline=True)
            embed.add_field(name="🖥️ الفريمات", value=f"{frames_value} FPS", inline=True)
            embed.set_footer(text="FG CLAN Discord Bot • Player Card Creation")
            
            view = RoleSelectionView(player_data)
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
            
            # التحقق من الفريمات وإضافة الرول
            roles_to_add = []
            if frames_value in frames_roles:
                role = interaction.guild.get_role(frames_roles[frames_value])
                if role:
                    roles_to_add.append(role)
            
            # التحقق من المركز وإضافة الرول
            position_lower = self.player_data.get('team_roles', '').lower().strip()
            if position_lower in position_roles:
                role = interaction.guild.get_role(position_roles[position_lower])
                if role:
                    roles_to_add.append(role)
            
            # إعطاء جميع الأدوار للمستخدم
            if roles_to_add:
                try:
                    await interaction.user.add_roles(*roles_to_add)
                    roles_names = [role.name for role in roles_to_add]
                    print(f"[ROLES] تم إعطاء الأدوار لـ {interaction.user.display_name}: {', '.join(roles_names)}")
                except Exception as e:
                    print(f"[ERROR] خطأ في إعطاء الأدوار: {e}")
            
            # إنشاء embed للبطاقة
            embed = discord.Embed(
                title="✅ تم إنشاء بطاقة اللاعب بنجاح!",
                color=0x00ff00
            )
            embed.add_field(name="🆔 معرف اللاعب", value=f"`{player_id}`", inline=True)
            embed.add_field(name="👤 الاسم", value=self.player_name.value, inline=True)
            embed.add_field(name="🎮 ID اللعبة", value=self.game_id.value, inline=True)
            embed.add_field(name="🎂 العمر", value=f"{age_value} سنة", inline=True)
            embed.add_field(name="📱 الجهاز", value=device_value, inline=True)
            embed.add_field(name="🖥️ الفريمات", value=f"{frames_value} FPS", inline=True)
            embed.add_field(name="⚔️ المركز", value=self.player_data.get('team_roles', 'غير محدد'), inline=True)
            embed.add_field(name="📅 تاريخ الإنشاء", value=datetime.now().strftime('%Y-%m-%d'), inline=True)
            embed.add_field(name="💬 Discord", value=interaction.user.mention, inline=True)
            
            embed.set_footer(text="FG CLAN Discord Bot • Player Card System")
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            
            await interaction.response.send_message(embed=embed)
            print(f"[SUCCESS] تم إنشاء بطاقة لاعب جديدة لـ {interaction.user.display_name} (ID: {player_id})")
            
        except Exception as e:
            print(f"[ERROR] خطأ في إنشاء بطاقة اللاعب: {e}")
            await interaction.response.send_message("❌ حدث خطأ أثناء إنشاء البطاقة. حاول مرة أخرى.", ephemeral=True)

# ==================== أوامر البوت ====================

# كلاسات القائمة التفاعلية

# Modal لإنشاء فريق جديد
class CreateTeamModal(discord.ui.Modal, title='إنشاء فريق جديد'):
    def __init__(self):
        super().__init__()
        
        self.team_name = discord.ui.TextInput(
            label="اسم الفريق",
            placeholder="أدخل اسم الفريق الجديد...",
            required=True,
            max_length=20
        )
        
        self.add_item(self.team_name)
    
    async def on_submit(self, interaction: discord.Interaction):
        # التحقق من رول الكلان
        clan_role_id = 1203378742202732625
        clan_role = discord.utils.get(interaction.user.roles, id=clan_role_id)
        if not clan_role:
            await interaction.response.send_message("❌ يجب أن تكون عضو في الكلان لاستخدام نظام الفرق!", ephemeral=True)
            return
            
        guild_id = str(interaction.guild.id)
        user_id = str(interaction.user.id)
        team_name = self.team_name.value.strip()
        
        # التحقق من صحة اسم الفريق
        if not team_name or len(team_name) == 0:
            await interaction.response.send_message("❌ يجب كتابة اسم الفريق!", ephemeral=True)
            return
        
        # إنشاء بيانات السيرفر إذا لم تكن موجودة
        if guild_id not in teams_data:
            teams_data[guild_id] = {}
        
        # التحقق من وجود الفريق
        if team_name in teams_data[guild_id]:
            await interaction.response.send_message(f"❌ الفريق `{team_name}` موجود بالفعل!", ephemeral=True)
            return
        
        # التحقق من أن المستخدم لا يملك فريق آخر
        for existing_team_name, team_data in teams_data[guild_id].items():
            if team_data['owner'] == user_id:
                await interaction.response.send_message(f"❌ لديك فريق بالفعل: `{existing_team_name}`\nلا يمكنك إنشاء أكثر من فريق واحد!", ephemeral=True)
                return
        
        try:
            # تنظيف اسم الفريق من أي رموز مشكلة
            clean_team_name = team_name.encode('ascii', 'ignore').decode('ascii')
            if not clean_team_name:
                clean_team_name = "Team"
            
            # إنشاء رول الفريق بالتنسيق المطلوب (تم تغيير الرمز لحل مشكلة Unicode)
            team_role = await interaction.guild.create_role(
                name=f"FG-{clean_team_name}-SQ",
                color=discord.Color.random(),
                mentionable=True
            )
            
            # إعطاء رول الفريق للقائد
            await interaction.user.add_roles(team_role)
            
            # إعطاء رول "تيم ليدر" تلقائياً
            team_leader_role_id = 1203379947142643752
            team_leader_role = interaction.guild.get_role(team_leader_role_id)
            if team_leader_role:
                await interaction.user.add_roles(team_leader_role)
                print(f"[TEAM] تم إعطاء رول تيم ليدر لـ {interaction.user.display_name}")
            
            # الحصول على الكاتيجوريات
            text_category_id = 1306640357500387328  # كاتيجوري قنوات الشات
            voice_category_id = 1203380511490179172  # كاتيجوري القنوات الصوتية
            
            text_category = interaction.guild.get_channel(text_category_id)
            voice_category = interaction.guild.get_channel(voice_category_id)
            
            # إعداد الصلاحيات للقنوات (مخفية عن الجميع إلا أعضاء الفريق)
            overwrites = {
                interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
                team_role: discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                    connect=True,
                    speak=True
                )
            }
            
            # إنشاء قناة الشات (تم تغيير الرموز لحل مشكلة Unicode)
            text_channel = None
            if text_category:
                text_channel = await interaction.guild.create_text_channel(
                    name=f"fg-{clean_team_name}-chat",
                    category=text_category,
                    overwrites=overwrites
                )
            
            # إنشاء القناة الصوتية (تم تغيير الرموز لحل مشكلة Unicode)
            voice_channel = None
            if voice_category:
                voice_channel = await interaction.guild.create_voice_channel(
                    name=f"fg-{clean_team_name}-voice",
                    category=voice_category,
                    overwrites=overwrites
                )
            
            # إنشاء بيانات الفريق
            teams_data[guild_id][team_name] = {
                'owner': user_id,
                'members': [user_id],
                'role_id': team_role.id,
                'text_channel_id': text_channel.id if text_channel else None,
                'voice_channel_id': voice_channel.id if voice_channel else None,
                'created_at': str(interaction.created_at)
            }
            
            save_teams()
            
            embed = discord.Embed(
                title="✅ تم إنشاء الفريق بنجاح!",
                description=f"**اسم الفريق:** {team_name}\n**القائد:** {interaction.user.mention}\n**الرول:** {team_role.mention}",
                color=0x00ff00
            )
            
            if text_channel:
                embed.add_field(name="💬 قناة الشات", value=text_channel.mention, inline=True)
            if voice_channel:
                embed.add_field(name="🔊 القناة الصوتية", value=voice_channel.mention, inline=True)
                
            embed.set_footer(text="FG CLAN • Teams System")
            
            # التأكد من عدم إرسال الرسالة مرتين
            if not interaction.response.is_done():
                await interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await interaction.followup.send(embed=embed, ephemeral=True)
            
        except discord.Forbidden:
            await interaction.response.send_message("لا أملك صلاحيات إنشاء الأدوار! تأكد من إعطائي صلاحيات إدارة الأدوار", ephemeral=True)
        except Exception as e:
            # تحويل رسالة الخطأ إلى ASCII لتجنب مشاكل Unicode
            error_msg = str(e).encode('ascii', 'ignore').decode('ascii')
            await interaction.response.send_message(f"حدث خطأ أثناء إنشاء الفريق: {error_msg}", ephemeral=True)
            print(f"[ERROR] خطأ في إنشاء الفريق: {e}")

# View لطلب الانضمام للفريق
class JoinRequestView(discord.ui.View):
    def __init__(self, team_name, requester, team_owner_id):
        super().__init__(timeout=300)  # 5 دقائق
        self.team_name = team_name
        self.requester = requester
        self.team_owner_id = team_owner_id
    
    @discord.ui.button(label="قبول", style=discord.ButtonStyle.green, emoji="✅")
    async def accept_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if str(interaction.user.id) != self.team_owner_id:
            await interaction.response.send_message("❌ فقط قائد الفريق يمكنه قبول الطلبات!", ephemeral=True)
            return
        
        guild_id = str(interaction.guild.id)
        user_id = str(self.requester.id)
        
        try:
            # إضافة المستخدم للفريق
            teams_data[guild_id][self.team_name]['members'].append(user_id)
            
            # إعطاء الرول للمستخدم
            team_data = teams_data[guild_id][self.team_name]
            team_role = interaction.guild.get_role(team_data['role_id'])
            if team_role:
                await self.requester.add_roles(team_role)
            
            save_teams()
            
            # إشعار قائد الفريق
            embed = discord.Embed(
                title="✅ تم قبول الطلب!",
                description=f"تم قبول {self.requester.mention} في الفريق `{self.team_name}` بنجاح",
                color=0x00ff00
            )
            await interaction.response.edit_message(embed=embed, view=None)
            
            # إشعار اللاعب بالقبول
            try:
                accept_embed = discord.Embed(
                    title="🎉 تم قبولك في الفريق!",
                    description=f"مبروك! تم قبولك في الفريق `{self.team_name}`",
                    color=0x00ff00
                )
                accept_embed.add_field(name="القائد", value=interaction.user.mention, inline=True)
                accept_embed.add_field(name="عدد الأعضاء", value=str(len(teams_data[guild_id][self.team_name]['members'])), inline=True)
                accept_embed.set_footer(text="FG CLAN • Teams System")
                
                await self.requester.send(embed=accept_embed)
            except:
                pass  # إذا فشل إرسال الرسالة الخاصة
                
        except Exception as e:
            await interaction.response.send_message(f"❌ حدث خطأ أثناء قبول الطلب: {e}", ephemeral=True)
    
    @discord.ui.button(label="رفض", style=discord.ButtonStyle.red, emoji="❌")
    async def reject_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if str(interaction.user.id) != self.team_owner_id:
            await interaction.response.send_message("❌ فقط قائد الفريق يمكنه رفض الطلبات!", ephemeral=True)
            return
        
        # إشعار قائد الفريق
        embed = discord.Embed(
            title="❌ تم رفض الطلب!",
            description=f"تم رفض طلب {self.requester.mention} للانضمام للفريق `{self.team_name}`",
            color=0xff0000
        )
        await interaction.response.edit_message(embed=embed, view=None)
        
        # إشعار اللاعب بالرفض
        try:
            reject_embed = discord.Embed(
                title="😔 تم رفض طلبك",
                description=f"عذراً، تم رفض طلبك للانضمام للفريق `{self.team_name}`",
                color=0xff0000
            )
            reject_embed.add_field(name="قائد الفريق", value=interaction.user.mention, inline=True)
            reject_embed.set_footer(text="FG CLAN • Teams System")
            
            await self.requester.send(embed=reject_embed)
        except:
            pass  # إذا فشل إرسال الرسالة الخاصة

# View لاختيار الفريق للانضمام
class JoinTeamView(discord.ui.View):
    def __init__(self, teams_list, requester):
        super().__init__(timeout=60)
        self.requester = requester
        
        # إضافة أزرار للفرق (أقصى 25 زر)
        for i, (team_name, team_data) in enumerate(teams_list.items()):
            if i >= 25:  # حد أقصى 25 زر
                break
                
            button = discord.ui.Button(
                label=f"{team_name} ({len(team_data['members'])} عضو)",
                style=discord.ButtonStyle.blurple,
                custom_id=f"join_{team_name}"
            )
            button.callback = self.create_join_callback(team_name, team_data)
            self.add_item(button)
    
    def create_join_callback(self, team_name, team_data):
        async def join_callback(interaction: discord.Interaction):
            user_id = str(interaction.user.id)
            guild_id = str(interaction.guild.id)
            
            # التحقق من أن المستخدم ليس عضو بالفعل
            if user_id in team_data['members']:
                await interaction.response.send_message(f"❌ أنت عضو في الفريق `{team_name}` بالفعل!", ephemeral=True)
                return
            
            # التحقق من أن المستخدم ليس في فريق آخر
            for existing_team_name, existing_team_data in teams_data[guild_id].items():
                if user_id in existing_team_data['members']:
                    await interaction.response.send_message(f"❌ أنت عضو في الفريق `{existing_team_name}` بالفعل!\nيجب مغادرة الفريق الحالي أولاً", ephemeral=True)
                    return
            
            # الحصول على قائد الفريق
            team_owner = interaction.guild.get_member(int(team_data['owner']))
            if not team_owner:
                await interaction.response.send_message("❌ لا يمكن العثور على قائد الفريق!", ephemeral=True)
                return
            
            # الحصول على بطاقة اللاعب إذا كانت موجودة
            player_info = ""
            if user_id in player_cards:
                card = player_cards[user_id]
                player_info = f"\n**🎮 معلومات اللاعب:**\n"
                player_info += f"• الاسم: {card['name']}\n"
                player_info += f"• ID اللعبة: {card['game_id']}\n"
                player_info += f"• العمر: {card['age']} سنة\n"
                player_info += f"• الجهاز: {card['device']}\n"
                player_info += f"• الفريمات: {card['frames']} FPS\n"
                player_info += f"• المركز: {card['team_role']}"
            else:
                player_info = "\n**ℹ️ لا توجد بطاقة لاعب لهذا العضو**"
            
            # إرسال طلب الانضمام لقائد الفريق
            try:
                request_embed = discord.Embed(
                    title="📩 طلب انضمام جديد للفريق",
                    description=f"**الفريق:** {team_name}\n**اللاعب:** {interaction.user.mention}\n**Discord:** {interaction.user.display_name}{player_info}",
                    color=0x0099ff
                )
                request_embed.set_thumbnail(url=interaction.user.display_avatar.url)
                request_embed.set_footer(text="FG CLAN • Teams System")
                
                view = JoinRequestView(team_name, interaction.user, team_data['owner'])
                await team_owner.send(embed=request_embed, view=view)
                
                # إشعار اللاعب بإرسال الطلب
                await interaction.response.send_message(f"✅ تم إرسال طلب الانضمام للفريق `{team_name}` لقائد الفريق {team_owner.mention}\nسيتم إشعارك بالرد قريباً!", ephemeral=True)
                
            except discord.Forbidden:
                await interaction.response.send_message(f"❌ لا يمكن إرسال رسالة خاصة لقائد الفريق {team_owner.mention}\nتأكد من أن الرسائل الخاصة مفتوحة", ephemeral=True)
            except Exception as e:
                await interaction.response.send_message(f"❌ حدث خطأ أثناء إرسال الطلب: {e}", ephemeral=True)
        
        return join_callback

# View الرئيسي لقائمة الفرق
class TeamMenuView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="إنشاء فريق", style=discord.ButtonStyle.green, emoji="➕")
    async def create_team_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # التحقق من رول الكلان
        clan_role_id = 1203378742202732625
        clan_role = discord.utils.get(interaction.user.roles, id=clan_role_id)
        if not clan_role:
            await interaction.response.send_message("❌ يجب أن تكون عضو في الكلان لاستخدام نظام الفرق!", ephemeral=True)
            return
            
        modal = CreateTeamModal()
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="انضمام لفريق", style=discord.ButtonStyle.blurple, emoji="👥")
    async def join_team_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # التحقق من رول الكلان
        clan_role_id = 1203378742202732625
        clan_role = discord.utils.get(interaction.user.roles, id=clan_role_id)
        if not clan_role:
            await interaction.response.send_message("❌ يجب أن تكون عضو في الكلان لاستخدام نظام الفرق!", ephemeral=True)
            return
            
        guild_id = str(interaction.guild.id)
        
        if guild_id not in teams_data or not teams_data[guild_id]:
            embed = discord.Embed(
                title="❌ لا توجد فرق متاحة",
                description="لا توجد فرق في هذا السيرفر حالياً. يمكنك إنشاء فريق جديد!",
                color=0xff0000
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
        
        embed = discord.Embed(
            title="👥 اختر الفريق للانضمام",
            description="اختر الفريق الذي تريد الانضمام إليه:",
            color=0x0099ff
        )
        
        view = JoinTeamView(teams_data[guild_id], interaction.user)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
    
    @discord.ui.button(label="معلومات فريق", style=discord.ButtonStyle.secondary, emoji="📋")
    async def team_info_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # التحقق من رول الكلان
        clan_role_id = 1203378742202732625
        clan_role = discord.utils.get(interaction.user.roles, id=clan_role_id)
        if not clan_role:
            await interaction.response.send_message("❌ يجب أن تكون عضو في الكلان لاستخدام نظام الفرق!", ephemeral=True)
            return
            
        # استخدام أمر !teaminfo الموجود
        guild_id = str(interaction.guild.id)
        user_id = str(interaction.user.id)
        
        # البحث عن فريق المستخدم
        user_team = None
        if guild_id in teams_data:
            for team_name, team_data in teams_data[guild_id].items():
                if user_id in team_data['members']:
                    user_team = team_name
                    break
        
        if not user_team:
            await interaction.response.send_message("❌ لست عضو في أي فريق!", ephemeral=True)
            return
        
        team_data = teams_data[guild_id][user_team]
        
        # جمع معلومات الأعضاء
        members_list = []
        owner = interaction.guild.get_member(int(team_data['owner']))
        owner_name = owner.display_name if owner else "غير معروف"
        
        for member_id in team_data['members']:
            member = interaction.guild.get_member(int(member_id))
            if member:
                if member_id == team_data['owner']:
                    members_list.append(f"👑 {member.display_name} (القائد)")
                else:
                    members_list.append(f"👤 {member.display_name}")
        
        # الحصول على الرول
        team_role = interaction.guild.get_role(team_data['role_id'])
        role_mention = team_role.mention if team_role else "غير موجود"
        
        embed = discord.Embed(
            title=f"📋 معلومات الفريق: {user_team}",
            color=team_role.color if team_role else 0x0099ff
        )
        
        embed.add_field(name="👑 القائد", value=owner_name, inline=True)
        embed.add_field(name="👥 عدد الأعضاء", value=str(len(team_data['members'])), inline=True)
        embed.add_field(name="🏷️ الرول", value=role_mention, inline=True)
        
        if members_list:
            embed.add_field(
                name="📝 قائمة الأعضاء",
                value="\n".join(members_list[:10]),  # أول 10 أعضاء
                inline=False
            )
        
        embed.add_field(
            name="📅 تاريخ الإنشاء",
            value=team_data.get('created_at', 'غير معروف')[:10],
            inline=True
        )
        
        embed.set_footer(text="FG CLAN • Teams System")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    @discord.ui.button(label="قائمة الفرق", style=discord.ButtonStyle.secondary, emoji="📜")
    async def list_teams_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # التحقق من رول الكلان
        clan_role_id = 1203378742202732625
        clan_role = discord.utils.get(interaction.user.roles, id=clan_role_id)
        if not clan_role:
            await interaction.response.send_message("❌ يجب أن تكون عضو في الكلان لاستخدام نظام الفرق!", ephemeral=True)
            return
            
        guild_id = str(interaction.guild.id)
        
        if guild_id not in teams_data or not teams_data[guild_id]:
            await interaction.response.send_message("❌ لا توجد فرق في هذا السيرفر!", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="📋 قائمة الفرق في السيرفر",
            description=f"إجمالي الفرق: {len(teams_data[guild_id])}",
            color=0x0099ff
        )
        
        teams_list = []
        for team_name, team_data in teams_data[guild_id].items():
            owner = interaction.guild.get_member(int(team_data['owner']))
            owner_name = owner.display_name if owner else "غير معروف"
            team_role = interaction.guild.get_role(team_data['role_id'])
            
            teams_list.append(
                f"**{team_name}**\n"
                f"👑 القائد: {owner_name}\n"
                f"👥 الأعضاء: {len(team_data['members'])}\n"
                f"🏷️ الرول: {team_role.mention if team_role else 'غير موجود'}\n"
            )
        
        # تقسيم القائمة إلى صفحات إذا كانت طويلة
        if len(teams_list) <= 5:
            embed.add_field(
                name="🎮 الفرق المتاحة",
                value="\n".join(teams_list),
                inline=False
            )
        else:
            # عرض أول 5 فرق فقط
            embed.add_field(
                name="🎮 الفرق المتاحة (أول 5 فرق)",
                value="\n".join(teams_list[:5]),
                inline=False
            )
            embed.add_field(
                name="ℹ️ ملاحظة",
                value=f"يتم عرض أول 5 فرق فقط من أصل {len(teams_list)} فريق",
                inline=False
            )
        
        embed.set_footer(text="FG CLAN • Teams System")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    @discord.ui.button(label="أوامر إدارية", style=discord.ButtonStyle.red, emoji="⚙️")
    async def admin_commands_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # التحقق من صلاحيات الإدارة
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ تحتاج صلاحيات المدير لاستخدام الأوامر الإدارية!", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="⚙️ **قائمة الأوامر الإدارية**",
            description="اختر العملية التي تريد القيام بها:",
            color=0xff0000
        )
        embed.add_field(
            name="🏆 **الخيارات المتاحة:**",
            value="""🎆 **أفضل لاعب في الأسبوع** - تهنئة لاعب مميز
🏆 **أفضل تيم في الأسبوع** - تهنئة فريق مميز
💎 **Diamond Team** - ترقية فريق للدايموند
🏅 **Golden Team** - ترقية فريق للذهبي
🥈 **Silver Team** - ترقية فريق للفضي""",
            inline=False
        )
        embed.set_footer(text="FG CLAN • Admin Commands")
        
        view = AdminCommandsView()
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

# ==================== نظام الأوامر الإدارية ====================

# Modal لأفضل لاعب في الأسبوع
class BestPlayerModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="أفضل لاعب في الأسبوع")
        
        self.player_id = discord.ui.TextInput(
            label="معرف اللاعب",
            placeholder="أدخل معرف اللاعب (Player ID)...",
            required=True,
            max_length=20
        )
        
        self.add_item(self.player_id)
    
    async def on_submit(self, interaction: discord.Interaction):
        try:
            # البحث عن اللاعب في بيانات البطاقات
            player_found = None
            player_member = None
            
            guild_id = str(interaction.guild.id)
            if guild_id in player_cards:
                for user_id, card_data in player_cards[guild_id].items():
                    if card_data.get('player_id') == self.player_id.value:
                        player_found = card_data
                        player_member = interaction.guild.get_member(int(user_id))
                        break
            
            if not player_found or not player_member:
                await interaction.response.send_message(f"❌ لم يتم العثور على لاعب بالمعرف: {self.player_id.value}", ephemeral=True)
                return
            
            # إرسال التهنئة في القناة المحددة
            channel = interaction.guild.get_channel(1402536081966108713)
            if channel:
                embed = discord.Embed(
                    title="🎆 تهنئة - أفضل لاعب في الأسبوع!",
                    description=f"تهانينا {player_member.mention}! 🎉\n\nلقد حصلت على لقب **أفضل لاعب في الأسبوع** لأدائك المميز!",
                    color=0xffd700
                )
                embed.add_field(
                    name="👤 اسم اللاعب",
                    value=player_found.get('name', 'غير محدد'),
                    inline=True
                )
                embed.add_field(
                    name="🆔 معرف اللاعب",
                    value=player_found.get('player_id', 'غير محدد'),
                    inline=True
                )
                embed.add_field(
                    name="🎮 مركز اللاعب",
                    value=player_found.get('team_role', 'غير محدد'),
                    inline=True
                )
                embed.set_thumbnail(url=player_member.display_avatar.url)
                embed.set_footer(text="FG CLAN • Best Player of the Week")
                
                await channel.send(embed=embed)
            
            # إعطاء رول أفضل لاعب في الأسبوع
            best_player_role = interaction.guild.get_role(1402537511494094930)
            if best_player_role:
                await player_member.add_roles(best_player_role)
            
            await interaction.response.send_message(f"✅ تم تهنئة {player_member.display_name} وإعطاؤه رول أفضل لاعب في الأسبوع!", ephemeral=True)
            print(f"[ADMIN] تم تهنئة {player_member.display_name} كأفضل لاعب في الأسبوع")
            
        except Exception as e:
            await interaction.response.send_message(f"❌ حدث خطأ: {e}", ephemeral=True)
            print(f"[ERROR] خطأ في تهنئة أفضل لاعب: {e}")

# Modal لأفضل تيم في الأسبوع
class BestTeamModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="أفضل تيم في الأسبوع")
        
        self.team_name = discord.ui.TextInput(
            label="اسم التيم",
            placeholder="أدخل اسم التيم...",
            required=True,
            max_length=50
        )
        
        self.add_item(self.team_name)
    
    async def on_submit(self, interaction: discord.Interaction):
        try:
            guild_id = str(interaction.guild.id)
            team_name = self.team_name.value
            
            # البحث عن الفريق
            if guild_id not in teams_data or team_name not in teams_data[guild_id]:
                await interaction.response.send_message(f"❌ لم يتم العثور على فريق بالاسم: {team_name}", ephemeral=True)
                return
            
            team_data = teams_data[guild_id][team_name]
            team_leader = interaction.guild.get_member(int(team_data['owner']))
            
            # إرسال التهنئة في القناة المحددة
            channel = interaction.guild.get_channel(1402536081966108713)
            if channel:
                embed = discord.Embed(
                    title="🏆 تهنئة - أفضل تيم في الأسبوع!",
                    description=f"تهانينا لفريق **{team_name}**! 🎉\n\nلقد حصلتم على لقب **أفضل تيم في الأسبوع** لأدائكم المميز!",
                    color=0x00ff00
                )
                embed.add_field(
                    name="👑 قائد الفريق",
                    value=team_leader.mention if team_leader else "غير محدد",
                    inline=True
                )
                embed.add_field(
                    name="👥 عدد الأعضاء",
                    value=str(len(team_data['members'])),
                    inline=True
                )
                embed.add_field(
                    name="🙏 شكر خاص",
                    value=f"شكراً {team_leader.mention if team_leader else 'لقائد الفريق'} على ما قدمه!",
                    inline=False
                )
                embed.set_footer(text="FG CLAN • Best Team of the Week")
                
                await channel.send(embed=embed)
            
            # إعطاء رول أفضل تيم في الأسبوع لجميع أعضاء الفريق
            best_team_role = interaction.guild.get_role(1402537575654096999)
            if best_team_role:
                for member_id in team_data['members']:
                    member = interaction.guild.get_member(member_id)
                    if member:
                        await member.add_roles(best_team_role)
            
            await interaction.response.send_message(f"✅ تم تهنئة فريق {team_name} وإعطاء جميع الأعضاء رول أفضل تيم في الأسبوع!", ephemeral=True)
            print(f"[ADMIN] تم تهنئة فريق {team_name} كأفضل تيم في الأسبوع")
            
        except Exception as e:
            await interaction.response.send_message(f"❌ حدث خطأ: {e}", ephemeral=True)
            print(f"[ERROR] خطأ في تهنئة أفضل تيم: {e}")

# Modal لترقية Diamond Team
class DiamondTeamModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Diamond Team")
        
        self.team_name = discord.ui.TextInput(
            label="اسم التيم",
            placeholder="أدخل اسم التيم...",
            required=True,
            max_length=50
        )
        
        self.add_item(self.team_name)
    
    async def on_submit(self, interaction: discord.Interaction):
        await self._promote_team(interaction, "Diamond", 1244202784098619422, 0x00ffff)
    
    async def _promote_team(self, interaction, tier_name, role_id, color):
        try:
            guild_id = str(interaction.guild.id)
            team_name = self.team_name.value
            
            # البحث عن الفريق
            if guild_id not in teams_data or team_name not in teams_data[guild_id]:
                await interaction.response.send_message(f"❌ لم يتم العثور على فريق بالاسم: {team_name}", ephemeral=True)
                return
            
            team_data = teams_data[guild_id][team_name]
            
            # إرسال التهنئة في القناة المحددة
            channel = interaction.guild.get_channel(1402536081966108713)
            if channel:
                embed = discord.Embed(
                    title=f"💎 تهنئة - ترقية إلى {tier_name} Team!",
                    description=f"تهانينا لفريق **{team_name}**! 🎉\n\nلقد تمت ترقيتكم إلى **{tier_name} Team** لأدائكم الاستثنائي!",
                    color=color
                )
                embed.add_field(
                    name="👥 عدد الأعضاء",
                    value=str(len(team_data['members'])),
                    inline=True
                )
                embed.add_field(
                    name="🎖️ المستوى الجديد",
                    value=f"{tier_name} Team",
                    inline=True
                )
                embed.set_footer(text=f"FG CLAN • {tier_name} Team Promotion")
                
                await channel.send(embed=embed)
            
            # إعطاء الرول الجديد لجميع أعضاء الفريق
            new_role = interaction.guild.get_role(role_id)
            if new_role:
                for member_id in team_data['members']:
                    member = interaction.guild.get_member(member_id)
                    if member:
                        await member.add_roles(new_role)
            
            await interaction.response.send_message(f"✅ تم ترقية فريق {team_name} إلى {tier_name} Team وإعطاء جميع الأعضاء الرول الجديد!", ephemeral=True)
            print(f"[ADMIN] تم ترقية فريق {team_name} إلى {tier_name} Team")
            
        except Exception as e:
            await interaction.response.send_message(f"❌ حدث خطأ: {e}", ephemeral=True)
            print(f"[ERROR] خطأ في ترقية الفريق: {e}")

# Modal لترقية Golden Team
class GoldenTeamModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Golden Team")
        
        self.team_name = discord.ui.TextInput(
            label="اسم التيم",
            placeholder="أدخل اسم التيم...",
            required=True,
            max_length=50
        )
        
        self.add_item(self.team_name)
    
    async def on_submit(self, interaction: discord.Interaction):
        await self._promote_team(interaction, "Golden", 1244202879439601715, 0xffd700)
    
    async def _promote_team(self, interaction, tier_name, role_id, color):
        try:
            guild_id = str(interaction.guild.id)
            team_name = self.team_name.value
            
            # البحث عن الفريق
            if guild_id not in teams_data or team_name not in teams_data[guild_id]:
                await interaction.response.send_message(f"❌ لم يتم العثور على فريق بالاسم: {team_name}", ephemeral=True)
                return
            
            team_data = teams_data[guild_id][team_name]
            
            # إرسال التهنئة في القناة المحددة
            channel = interaction.guild.get_channel(1402536081966108713)
            if channel:
                embed = discord.Embed(
                    title=f"🏅 تهنئة - ترقية إلى {tier_name} Team!",
                    description=f"تهانينا لفريق **{team_name}**! 🎉\n\nلقد تمت ترقيتكم إلى **{tier_name} Team** لأدائكم الاستثنائي!",
                    color=color
                )
                embed.add_field(
                    name="👥 عدد الأعضاء",
                    value=str(len(team_data['members'])),
                    inline=True
                )
                embed.add_field(
                    name="🎖️ المستوى الجديد",
                    value=f"{tier_name} Team",
                    inline=True
                )
                embed.set_footer(text=f"FG CLAN • {tier_name} Team Promotion")
                
                await channel.send(embed=embed)
            
            # إعطاء الرول الجديد لجميع أعضاء الفريق
            new_role = interaction.guild.get_role(role_id)
            if new_role:
                for member_id in team_data['members']:
                    member = interaction.guild.get_member(member_id)
                    if member:
                        await member.add_roles(new_role)
            
            await interaction.response.send_message(f"✅ تم ترقية فريق {team_name} إلى {tier_name} Team وإعطاء جميع الأعضاء الرول الجديد!", ephemeral=True)
            print(f"[ADMIN] تم ترقية فريق {team_name} إلى {tier_name} Team")
            
        except Exception as e:
            await interaction.response.send_message(f"❌ حدث خطأ: {e}", ephemeral=True)
            print(f"[ERROR] خطأ في ترقية الفريق: {e}")

# Modal لترقية Silver Team
class SilverTeamModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Silver Team")
        
        self.team_name = discord.ui.TextInput(
            label="اسم التيم",
            placeholder="أدخل اسم التيم...",
            required=True,
            max_length=50
        )
        
        self.add_item(self.team_name)
    
    async def on_submit(self, interaction: discord.Interaction):
        await self._promote_team(interaction, "Silver", 1244202967050096671, 0xc0c0c0)
    
    async def _promote_team(self, interaction, tier_name, role_id, color):
        try:
            guild_id = str(interaction.guild.id)
            team_name = self.team_name.value
            
            # البحث عن الفريق
            if guild_id not in teams_data or team_name not in teams_data[guild_id]:
                await interaction.response.send_message(f"❌ لم يتم العثور على فريق بالاسم: {team_name}", ephemeral=True)
                return
            
            team_data = teams_data[guild_id][team_name]
            
            # إرسال التهنئة في القناة المحددة
            channel = interaction.guild.get_channel(1402536081966108713)
            if channel:
                embed = discord.Embed(
                    title=f"🥈 تهنئة - ترقية إلى {tier_name} Team!",
                    description=f"تهانينا لفريق **{team_name}**! 🎉\n\nلقد تمت ترقيتكم إلى **{tier_name} Team** لأدائكم الاستثنائي!",
                    color=color
                )
                embed.add_field(
                    name="👥 عدد الأعضاء",
                    value=str(len(team_data['members'])),
                    inline=True
                )
                embed.add_field(
                    name="🎖️ المستوى الجديد",
                    value=f"{tier_name} Team",
                    inline=True
                )
                embed.set_footer(text=f"FG CLAN • {tier_name} Team Promotion")
                
                await channel.send(embed=embed)
            
            # إعطاء الرول الجديد لجميع أعضاء الفريق
            new_role = interaction.guild.get_role(role_id)
            if new_role:
                for member_id in team_data['members']:
                    member = interaction.guild.get_member(member_id)
                    if member:
                        await member.add_roles(new_role)
            
            await interaction.response.send_message(f"✅ تم ترقية فريق {team_name} إلى {tier_name} Team وإعطاء جميع الأعضاء الرول الجديد!", ephemeral=True)
            print(f"[ADMIN] تم ترقية فريق {team_name} إلى {tier_name} Team")
            
        except Exception as e:
            await interaction.response.send_message(f"❌ حدث خطأ: {e}", ephemeral=True)
            print(f"[ERROR] خطأ في ترقية الفريق: {e}")

# View للأوامر الإدارية
class AdminCommandsView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="أفضل لاعب في الأسبوع", style=discord.ButtonStyle.green, emoji="🎆")
    async def best_player_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = BestPlayerModal()
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="أفضل تيم في الأسبوع", style=discord.ButtonStyle.blurple, emoji="🏆")
    async def best_team_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = BestTeamModal()
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="Diamond Team", style=discord.ButtonStyle.gray, emoji="💎")
    async def diamond_team_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = DiamondTeamModal()
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="Golden Team", style=discord.ButtonStyle.gray, emoji="🏅")
    async def golden_team_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = GoldenTeamModal()
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="Silver Team", style=discord.ButtonStyle.gray, emoji="🥈")
    async def silver_team_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = SilverTeamModal()
        await interaction.response.send_modal(modal)

class HelpView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="🎮 بطاقات اللاعبين", style=discord.ButtonStyle.primary)
    async def players_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="🎮 أوامر بطاقات اللاعبين",
            description="إدارة بطاقات اللاعبين والبحث عنهم",
            color=0x00ff00
        )
        embed.add_field(
            name="📝 الأوامر المتاحة",
            value="`!creatcard` - إنشاء بطاقة لاعب جديدة\n"
                  "`!profile [@member]` - عرض بطاقة اللاعب\n"
                  "`!deletecard [@member]` - حذف بطاقة اللاعب\n"
                  "`!findplayer <معرف>` - البحث عن لاعب بالمعرف\n"
                  "`!playerslist` - عرض قائمة جميع اللاعبين",
            inline=False
        )
        embed.set_footer(text="FG CLAN Discord Bot • Player Cards System")
        await interaction.response.edit_message(embed=embed, view=BackView())
    
    @discord.ui.button(label="⚠️ التحذيرات", style=discord.ButtonStyle.danger)
    async def warnings_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="⚠️ أوامر التحذيرات",
            description="إدارة تحذيرات الأعضاء ومراقبة السلوك",
            color=0xff9900
        )
        embed.add_field(
            name="📝 الأوامر المتاحة",
            value="`!warn <@عضو> [سبب]` - إعطاء تحذير لعضو\n"
                  "`!warnings [@عضو]` - عرض تحذيرات عضو\n"
                  "`!clearwarnings <@عضو>` - مسح جميع تحذيرات عضو",
            inline=False
        )
        embed.set_footer(text="FG CLAN Discord Bot • Warning System")
        await interaction.response.edit_message(embed=embed, view=BackView())
    

    
    @discord.ui.button(label="👥 نظام الفرق", style=discord.ButtonStyle.success)
    async def teams_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="👥 أوامر نظام الفرق",
            description="إنشاء وإدارة فرق اللعب والقنوات",
            color=0x9932cc
        )
        embed.add_field(
            name="📝 الأوامر المتاحة",
            value="`!createteam <اسم>` - إنشاء فريق جديد\n"
                  "`!jointeam <اسم>` - الانضمام لفريق\n"
                  "`!leaveteam <اسم>` - مغادرة فريق\n"
                  "`!teaminfo <اسم>` - عرض معلومات الفريق\n"
                  "`!listteams` - عرض قائمة جميع الفرق\n"
                  "`!deleteteam <اسم>` - حذف فريق (للقائد فقط)",
            inline=False
        )
        embed.set_footer(text="FG CLAN Discord Bot • Teams System")
        await interaction.response.edit_message(embed=embed, view=BackView())
    
    @discord.ui.button(label="🏋️ التدريب", style=discord.ButtonStyle.secondary)
    async def training_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="🏋️ أوامر التدريب",
            description="إدارة تذكيرات التدريب والجلسات",
            color=0xff6600
        )
        embed.add_field(
            name="📝 الأوامر المتاحة",
            value="`!setuptrainreminder [رسالة]` - إعداد تذكير التدريب\n"
                  "`!sendtrainreminder` - إرسال تذكير التدريب يدوياً",
            inline=False
        )
        embed.set_footer(text="FG CLAN Discord Bot • Training System")
        await interaction.response.edit_message(embed=embed, view=BackView())
    
    @discord.ui.button(label="📢 الخط التلقائي", style=discord.ButtonStyle.secondary)
    async def auto_line_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="📢 أوامر الخط التلقائي",
            description="إرسال رسائل لعدة قنوات في نفس الوقت",
            color=0x0099ff
        )
        embed.add_field(
            name="📝 الأوامر المتاحة",
            value="`!خط` أو `!خط قنوات` - اختيار قنوات الخط التلقائي\n"
                  "`!خط تلقائي <رسالتك>` - إرسال رسالة لجميع القنوات\n"
                  "`!قنوات` - عرض القنوات المختارة",
            inline=False
        )
        embed.set_footer(text="FG CLAN Discord Bot • Auto Line System")
        await interaction.response.edit_message(embed=embed, view=BackView())
    

    


class BackView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="⬅️ عودة للقائمة الرئيسية", style=discord.ButtonStyle.primary)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="📋 قائمة أوامر FG CLAN Bot",
            description="اختر فئة الأوامر التي تريد عرضها:",
            color=0x00ff00
        )
        embed.add_field(
            name="🎯 الفئات المتاحة",
            value="🎮 **بطاقات اللاعبين** - إدارة بطاقات اللاعبين والبحث\n"
                  "⚠️ **التحذيرات** - إدارة تحذيرات الأعضاء\n"
                  "👥 **نظام الفرق** - إنشاء وإدارة الفرق\n"
                  "📢 **الخط التلقائي** - إرسال رسائل لعدة قنوات\n"
                  "🏋️ **التدريب** - تذكيرات ونصائح التدريب\n"
                  "🔥 **كلان** - معلومات وأوامر الكلان",
            inline=False
        )
        embed.add_field(
            name="🔧 أوامر إضافية",
            value="`!userinfo [@عضو]` - معلومات العضو الشاملة\n"
                  "`!helpme` - عرض هذه القائمة",
            inline=False
        )
        embed.set_thumbnail(url=interaction.client.user.display_avatar.url)
        await interaction.response.edit_message(embed=embed, view=HelpView())

# قائمة للـ helpme - تحتوي على خيار كلان وأغاني
class HelpmeClanSelectMenu(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="👑 لعرض أوامر الإدارة", description="أوامر إدارة السيرفر", value="admin"),
            discord.SelectOption(label="⚙️ لعرض الأوامر العامة", description="الأوامر العامة للبوت", value="general"),
            discord.SelectOption(label="🔥 لعرض أوامر الكلان", description="أوامر الكلان المتخصصة", value="clan"),
            discord.SelectOption(label="🎵 لعرض أوامر الأغاني", description="أوامر تشغيل الأغاني", value="music")
        ]
        
        super().__init__(
            placeholder="اختر فئة الأوامر التي تريد عرضها...",
            min_values=1,
            max_values=1,
            options=options
        )
    
    async def callback(self, interaction: discord.Interaction):
        selected_value = self.values[0]
        
        if selected_value == "admin":
            embed = discord.Embed(
                title="👑 أوامر الإدارة",
                description="أوامر إدارة السيرفر والأعضاء:",
                color=0xFFD700  # لون ذهبي
            )
            
            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!ban [العضو]` - حظر عضو من السيرفر\n"
                      "`!kick [العضو]` - طرد عضو من السيرفر\n"
                      "`!mute [العضو]` - كتم عضو\n"
                      "`!unmute [العضو]` - إلغاء كتم عضو\n"
                      "`!clear [العدد]` - حذف رسائل\n"
                      "`!role [العضو] [الرول]` - إعطاء رول لعضو",
                inline=False
            )
            
            embed.set_footer(text="FG CLAN Bot | أوامر الإدارة")
            
            view = AdminBackView()
            await interaction.response.edit_message(embed=embed, view=view)
            
        elif selected_value == "general":
            embed = discord.Embed(
                title="⚙️ الأوامر العامة",
                description="الأوامر العامة للبوت:",
                color=0x00BFFF  # لون أزرق فاتح
            )
            
            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!ping` - فحص سرعة البوت\n"
                      "`!info` - معلومات البوت\n"
                      "`!avatar [العضو]` - عرض صورة العضو\n"
                      "`!serverinfo` - معلومات السيرفر\n"
                      "`!userinfo [العضو]` - معلومات العضو\n"
                      "`!say [النص]` - جعل البوت يقول شيء",
                inline=False
            )
            
            embed.set_footer(text="FG CLAN Bot | الأوامر العامة")
            
            view = GeneralBackView()
            await interaction.response.edit_message(embed=embed, view=view)
            
        elif selected_value == "clan":
            embed = discord.Embed(
                title="📋 قائمة أوامر FG CLAN Bot",
                description="🎯 الفئات المتاحة\n\n"
                           "🎮 بطاقات اللاعبين - إدارة بطاقات اللاعبين والبحث\n"
                           "⚠️ التحذيرات - إدارة تحذيرات الأعضاء\n"
                           "👥 نظام الفرق - إنشاء وإدارة الفرق\n"
                           "📢 الخط التلقائي - إرسال رسائل لعدة قنوات\n"
                           "🏋️ التدريب - تذكيرات ونصائح التدريب",
                color=0x00ff00
            )
            
            view = ClanMenuView()
            await interaction.response.edit_message(embed=embed, view=view)
            
        elif selected_value == "music":
            embed = discord.Embed(
                title="🎵 أوامر الأغاني",
                description="أوامر تشغيل الأغاني:",
                color=0x1DB954  # لون سبوتفاي الأخضر
            )
            
            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!pl [اسم الأغنية]` - تشغيل الأغاني\n"
                      "`!stop` - إيقاف الأغنية الحالية\n"
                      "`!pause` - إيقاف مؤقت للأغنية\n"
                      "`!resume` - استكمال تشغيل الأغنية\n"
                      "`!skip` - تخطي الأغنية الحالية\n"
                      "`!queue` - عرض قائمة الأغاني\n"
                      "`!volume [الرقم]` - تغيير مستوى الصوت",
                inline=False
            )
            
            embed.set_footer(text="FG CLAN Bot | نظام الأغاني")
            
            view = MusicBackView( )
            await interaction.response.edit_message(embed=embed, view=view)

# قائمة للـ clan - تحتوي على جميع الفئات
class ClanSelectMenu(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="🎮 بطاقات اللاعبين",
                value="players",
                description="إدارة بطاقات اللاعبين والبحث",
                emoji="🎮"
            ),
            discord.SelectOption(
                label="⚠️ التحذيرات",
                value="warnings",
                description="إدارة تحذيرات الأعضاء",
                emoji="⚠️"
            ),
            discord.SelectOption(
                label="👥 نظام الفرق",
                value="teams",
                description="إنشاء وإدارة الفرق",
                emoji="👥"
            ),
            discord.SelectOption(
                label="📢 الخط التلقائي",
                value="auto_line",
                description="إرسال رسائل لعدة قنوات",
                emoji="📢"
            ),
            discord.SelectOption(
                label="🏋️ التدريب",
                value="training",
                description="تذكيرات ونصائح التدريب",
                emoji="🏋️"
            )
        ]
        
        super().__init__(
            placeholder="اختر فئة الأوامر التي تريد عرضها...",
            min_values=1,
            max_values=1,
            options=options
        )
    
    async def callback(self, interaction: discord.Interaction):
        selected_value = self.values[0]
        
        if selected_value == "players":
            embed = discord.Embed(
                title="🎮 بطاقات اللاعبين",
                description="أوامر إدارة بطاقات اللاعبين والبحث:",
                color=0x00ff00
            )
            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!creatcard` - إنشاء بطاقة لاعب جديدة\n`!profile [@عضو]` - عرض بطاقة اللاعب\n`!deletecard [@عضو]` - حذف بطاقة اللاعب\n`!findplayer [معرف]` - البحث عن لاعب بالمعرف\n`!listplayers` - عرض قائمة جميع اللاعبين",
                inline=False
            )
            embed.set_footer(text="FG CLAN Bot | بطاقات اللاعبين")
            
        elif selected_value == "warnings":
            embed = discord.Embed(
                title="⚠️ التحذيرات",
                description="أوامر إدارة تحذيرات الأعضاء:",
                color=0xff9900
            )
            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!warn [@عضو] [السبب]` - إعطاء تحذير لعضو\n`!warnings [@عضو]` - عرض تحذيرات عضو\n`!clearwarnings [@عضو]` - مسح جميع تحذيرات عضو",
                inline=False
            )
            embed.set_footer(text="FG CLAN Bot | نظام التحذيرات")
            
        elif selected_value == "teams":
            embed = discord.Embed(
                title="👥 نظام الفرق",
                description="أوامر إنشاء وإدارة الفرق:",
                color=0x0099ff
            )
            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!teammenu` - عرض قائمة الفرق التفاعلية\n`!createteammenu` - إنشاء قائمة فرق في قناة محددة",
                inline=False
            )
            embed.set_footer(text="FG CLAN Bot | نظام الفرق")
            
        elif selected_value == "auto_line":
            embed = discord.Embed(
                title="📢 الخط التلقائي",
                description="أوامر إرسال رسائل لعدة قنوات:",
                color=0xff0099
            )
            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!line setup` - إعداد قنوات الخط التلقائي\n`!line send [الرسالة]` - إرسال رسالة للقنوات المحددة\n`!line list` - عرض قائمة قنوات الخط التلقائي",
                inline=False
            )
            embed.set_footer(text="FG CLAN Bot | الخط التلقائي")
            
        elif selected_value == "training":
            embed = discord.Embed(
                title="🏋️ التدريب",
                description="تذكيرات ونصائح التدريب:",
                color=0x9900ff
            )
            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!setuptraining [الرسالة]` - إعداد رسالة تذكير التدريب\n`!sendtraining` - إرسال تذكير التدريب يدوياً",
                inline=False
            )
            embed.set_footer(text="FG CLAN Bot | نظام التدريب")
        
        view = ClanBackToClanView()
        await interaction.response.edit_message(embed=embed, view=view)

# View للرجوع إلى قائمة الكلان الرئيسية
class ClanBackToClanView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="🔙 رجوع للقائمة السابقة", style=discord.ButtonStyle.secondary, emoji="🔙")
    async def back_to_clan(self, interaction: discord.Interaction, button: discord.ui.Button):
        """زر الرجوع لقائمة الكلان الرئيسية"""
        embed = discord.Embed(
            title="🏆 أوامر FG CLAN المتطورة 🏆",
            description="**مرحباً بك في قائمة أوامر الكلان الحصرية!** ⚡\n\n" +
                       "🎮 **هذه الأوامر مخصصة لأعضاء الكلان المميزين**\n\n" +
                       "📋 **الفئات المتاحة:**\n" +
                       "🃏 **بطاقات اللاعبين** - إنشاء وإدارة البطاقات\n" +
                       "⚠️ **التحذيرات** - نظام إدارة التحذيرات\n" +
                       "👥 **نظام الفرق** - إنشاء وإدارة الفرق\n" +
                       "📢 **الخط التلقائي** - إرسال رسائل متعددة\n" +
                       "🏋️ **التدريب** - تذكيرات ونصائح التطوير\n\n" +
                       "🔥 **اختر الفئة من القائمة أدناه للبدء!**",
            color=0x32cd32
        )
        embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else interaction.client.user.display_avatar.url)
        embed.set_footer(text="🏆 FG CLAN Bot PREMIUM | DEV: JOE 👑 | نظام إدارة الكلان الأفضل", icon_url=interaction.guild.icon.url if interaction.guild.icon else interaction.client.user.display_avatar.url)
        
        view = ClanMenuView()
        await interaction.response.edit_message(embed=embed, view=view)

# View للـ helpme
class HelpmeClanView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(HelpmeClanSelectMenu())

# View للـ clan
class ClanMenuView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(ClanSelectMenu())
        
    @discord.ui.button(label="🎮 قائمة الفرق", style=discord.ButtonStyle.primary, emoji="🎮")
    async def teammenu_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """زر مباشر لعرض قائمة الفرق"""
        embed = discord.Embed(
            title="🎮 **مركز إدارة الفرق**",
            description="```مرحباً بك في مركز إدارة الفرق! اختر ما تريد القيام به من الأزرار أدناه 🚀```",
            color=0x0099ff
        )
        
        embed.add_field(
            name="📋 **الخيارات المتاحة:**",
            value="""🔹 **إنشاء فريق** - إنشاء فريق جديد
🔹 **انضمام لفريق** - الانضمام لفريق موجود
🔹 **معلومات فريق** - عرض معلومات الفرق
🔹 **قائمة الفرق** - عرض جميع الفرق""",
            inline=False
        )
        
        embed.set_footer(text="FG CLAN - نظام إدارة الفرق")
        embed.timestamp = interaction.created_at
        
        view = TeamMenuView()
        view.add_item(ClanBackToClanButton())
        await interaction.response.edit_message(embed=embed, view=view)

# View للعودة لقائمة clan
class ClanBackToClanView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="⬅️ رجوع للقائمة السابقة", style=discord.ButtonStyle.primary)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="📋 قائمة أوامر FG CLAN Bot",
            description="🎯 الفئات المتاحة\n\n"
                       "🎮 بطاقات اللاعبين - إدارة بطاقات اللاعبين والبحث\n"
                       "⚠️ التحذيرات - إدارة تحذيرات الأعضاء\n"
                       "👥 نظام الفرق - إنشاء وإدارة الفرق\n"
                       "📢 الخط التلقائي - إرسال رسائل لعدة قنوات\n"
                       "🏋️ التدريب - تذكيرات ونصائح التدريب",
            color=0x00ff00
        )
        
        view = ClanMenuView()
        await interaction.response.edit_message(embed=embed, view=view)

# View للعودة من صفحة الأغاني لـ helpme
class MusicBackView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="⬅️ رجوع للقائمة السابقة", style=discord.ButtonStyle.primary)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="🔥 FIERY GHOST • CLAN",
            description=f"مرحباً @FG・چــــــــــــو\n\n"
                       f"اسمي = FG • CLAN 👑\n"
                       f"البوت الرسمي للكلان\n"
                       f"انا في = {len(interaction.client.guilds)} خادم 🕐\n\n"
                       f"DEV: JOE",
            color=0x8B0000  # لون أحمر داكن
        )
        embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else interaction.client.user.display_avatar.url)
        embed.set_image(url="https://cdn.discordapp.com/attachments/1278362828377690223/1315003406024310916/1.gif?ex=6894dedb&is=68938d5b&hm=dd7d29265f8ffc205c74259c4521e2f3fd341538c61113cce85bddd2d966ad9b&")
        
        view = HelpmeClanView()
        await interaction.response.edit_message(embed=embed, view=view)

# ==================== قوائم المساعدة التفاعلية ====================

# شريط اختيار الأوامر الرئيسي
class HelpSelectMenu(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="🛡️ أوامر الإدارة",
                value="admin",
                description="أوامر إدارة السيرفر والأعضاء",
                emoji="🛡️"
            ),
            discord.SelectOption(
                label="👥 الأوامر العامة",
                value="general",
                description="أوامر متاحة لجميع الأعضاء",
                emoji="👥"
            ),
            discord.SelectOption(
                label="🏆 أوامر الكلان",
                value="clan",
                description="أوامر خاصة بكلان FG",
                emoji="🏆"
            ),
            discord.SelectOption(
                label="🎵 أوامر الأغاني",
                value="music",
                description="نظام تشغيل الأغاني المتطور",
                emoji="🎵"
            )
        ]
        
        super().__init__(
            placeholder="اختر فئة الأوامر التي تريد عرضها...",
            min_values=1,
            max_values=1,
            options=options
        )
    
    async def callback(self, interaction: discord.Interaction):
        selected_value = self.values[0]
        
        if selected_value == "admin":
            embed = discord.Embed(
                title="⚡🔧 وحدة التحكم الإدارية المتقدمة 🔧⚡",
                description="```\n╔═══════════════════════════════════════════════════════╗\n║  💎👑 نظام الإدارة الملكي الماسي الفاخر 👑💎  ║\n║                                                       ║\n║     🏰 أدوات التحكم الإمبراطورية المتقدمة 🏰      ║\n║        للمديرين والنخبة الحاكمة فقط!              ║\n╚═══════════════════════════════════════════════════════╝\n```\n\n✨ **استخدم هذه الصلاحيات الماسية بحكمة وعدالة!** ✨",
                color=0xff00ff
            )

            embed.add_field(
                name="👮 إدارة الأعضاء",
                value="`!ban [@عضو] [سبب]` - حظر عضو\n`!kick [@عضو] [سبب]` - طرد عضو\n`!mute [@عضو] [وقت] [سبب]` - كتم عضو\n`!unmute [@عضو]` - إلغاء كتم عضو\n`!warn [@عضو] [سبب]` - إعطاء تحذير\n`!nickname [@عضو] [لقب]` - تغيير لقب عضو",
                inline=False
            )
            embed.add_field(
                name="🎭 إدارة الأدوار",
                value="`!addrole [@عضو] [دور]` - إضافة دور لعضو\n`!removerole [@عضو] [دور]` - إزالة دور من عضو\n`!roles [@عضو]` - عرض أدوار عضو أو السيرفر",
                inline=False
            )
            embed.add_field(
                name="💬 إدارة الرسائل والقنوات",
                value="`!clear [عدد]` - حذف رسائل\n`!say [رسالة]` - جعل البوت يقول رسالة\n`!embed [عنوان] [وصف]` - إنشاء embed\n`!lock [#قناة]` - قفل قناة\n`!unlock [#قناة]` - إلغاء قفل قناة\n`!slowmode [ثواني]` - تفعيل الوضع البطيء",
                inline=False
            )
            embed.set_footer(text="⚠️ تحتاج صلاحيات إدارية لاستخدام هذه الأوامر | DEV: JOE 👑")
            
        elif selected_value == "general":
            embed = discord.Embed(
                title="🌟🎯 مركز الخدمات الرقمية العامة 🎯🌟",
                description="```\n╔═══════════════════════════════════════════════════════╗\n║    ✨💫 الخدمات الذهبية العامة المتميزة 💫✨    ║\n║                                                       ║\n║      🌟 أدوات ترفيهية وتفاعلية راقية 🌟           ║\n║         متاحة لجميع رعايا الإمبراطورية!           ║\n╚═══════════════════════════════════════════════════════╝\n```\n\n🎭 **استمتع بالخدمات الذهبية المجانية للجميع!** 🎭",
                color=0xffd700
            )

            embed.add_field(
                name="👤 معلومات الأعضاء",
                value="`!serverinfo` - معلومات السيرفر\n`!userinfo [@عضو]` - معلومات عضو\n`!avatar [@عضو]` - صورة العضو الشخصية\n`!ping` - سرعة استجابة البوت",
                inline=False
            )
            embed.add_field(
                name="🔧 أدوات مفيدة",
                value="`!helpme` - قائمة المساعدة الرئيسية\n`!invite` - رابط دعوة البوت\n`!support` - رابط الدعم الفني",
                inline=False
            )
            embed.set_footer(text="✅ متاحة لجميع الأعضاء | 💎 PREMIUM BOT | DEV: JOE 👑")
            
        elif selected_value == "clan":
            embed = discord.Embed(
                title="🚀⚡ FG CLAN - القاعدة الإلكترونية المتطورة ⚡🚀",
                description="```\n╔═══════════════════════════════════════════════════════╗\n║   🔥💎 إمبراطورية FG CLAN الماسية الحصرية 💎🔥   ║\n║                                                       ║\n║      👑 أدوات النخبة والمحاربين الأسطوريين 👑      ║\n║         للفرسان المختارين والأبطال فقط!           ║\n╚═══════════════════════════════════════════════════════╝\n```\n\n⚔️ **أسلحة وأدوات الإمبراطورية الماسية الحصرية!** ⚔️",
                color=0xff4500
            )

            embed.add_field(
                name="🎮 إدارة اللاعبين",
                value="`!creatcard` - إنشاء بطاقة لاعب\n`!profile [@عضو]` - عرض بطاقة لاعب\n`!findplayer [معرف]` - البحث عن لاعب\n`!playerslist` - قائمة اللاعبين",
                inline=False
            )
            embed.add_field(
                name="⚠️ نظام التحذيرات",
                value="`!warn [@عضو] [سبب]` - إعطاء تحذير\n`!warnings [@عضو]` - عرض تحذيرات عضو\n`!clearwarnings [@عضو]` - مسح التحذيرات",
                inline=False
            )
            embed.add_field(
                name="👥 نظام الفرق",
                value="`!teammenu` - قائمة الفرق التفاعلية\n`!createteam [اسم الفريق]` - إنشاء فريق جديد\n`!jointeam [اسم الفريق]` - الانضمام لفريق\n`!leaveteam` - مغادرة الفريق الحالي\n`!teaminfo [اسم الفريق]` - معلومات فريق",
                inline=False
            )
            embed.add_field(
                name="🏋️ التدريب",
                value="`!setuptrainreminder` - إعداد تذكير التدريب\n`!sendtrainreminder` - إرسال تذكير التدريب يدوياً\n`!traininginfo` - معلومات التدريب القادم",
                inline=False
            )
            embed.set_footer(text="🔥 FG CLAN - نظام إدارة الكلان | 💎 PREMIUM | DEV: JOE 👑")
            
        elif selected_value == "music":
            embed = discord.Embed(
                title="🎵🌈 محطة الموسيقى الإلكترونية المتطورة 🌈🎵",
                description="```\n╔═══════════════════════════════════════════════════════╗\n║    🎶💎 استوديو الموسيقى الماسي الفاخر 💎🎶    ║\n║                                                       ║\n║     🎭 نظام صوتي إمبراطوري عالي الجودة 🎭        ║\n║      مع دعم Spotify & YouTube المتطور!            ║\n╚═══════════════════════════════════════════════════════╝\n```\n\n🎼 **اجعل أذنيك تستمتع بسيمفونية ماسية راقية!** 🎼",
                color=0x8a2be2
            )

            embed.add_field(
                name="🎶 التشغيل",
                value="`!pl [اسم الأغنية]` - تشغيل أغنية من YouTube/Spotify\n`!stop` - إيقاف التشغيل\n`!pause` - إيقاف مؤقت\n`!resume` - استكمال التشغيل",
                inline=False
            )
            embed.add_field(
                name="🎧 الميزات",
                value="• دعم البحث في Spotify\n• دعم روابط Spotify المباشرة\n• تشغيل عالي الجودة\n• معلومات مفصلة للأغاني",
                inline=False
            )
            embed.add_field(
                name="⚙️ الإعدادات",
                value="`!spotify_setup` - إعداد Spotify (للمطورين)",
                inline=False
            )
            embed.set_footer(text="🎵 نظام الأغاني المتطور - يدعم Spotify و YouTube | DEV: JOE 👑")
        
        view = BackToMainHelpView()
        await interaction.response.edit_message(embed=embed, view=view)

class HelpMenuView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(HelpSelectMenu())

class BackToMainHelpView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="⬅️ العودة للقائمة الرئيسية", style=discord.ButtonStyle.primary)
    async def back_to_main(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="🔥🎮 مرحباً بك في FG CLAN Bot 🎮🔥",
            description="```ansi\n\u001b[1;32m╔══════════════════════════════════════╗\n\u001b[1;33m║      🎯 أهلاً وسهلاً بك في عالم      ║\n\u001b[1;31m║    🏆 بوت FG CLAN الرسمي والمتطور! 🏆    ║\n\u001b[1;34m║                                      ║\n\u001b[1;35m║  🎆 اختر الفئة المطلوبة من القائمة 🎆  ║\n\u001b[1;36m║    المنسدلة أدناه واستمتع بالتجربة!    ║\n\u001b[1;32m╚══════════════════════════════════════╝\n```\n\n🔥 **FIERY GHOST CLAN - نحن الأقوى!** 🔥",
            color=0xff4500
        )
        embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else interaction.client.user.display_avatar.url)
        embed.set_footer(text="💎✨ FG CLAN الإمبراطورية الماسية الفاخرة ✨💎 | DEV: JOE 👑", icon_url=interaction.guild.icon.url if interaction.guild.icon else interaction.client.user.display_avatar.url)
        
        view = HelpMenuView()
        await interaction.response.edit_message(embed=embed, view=view)

@bot.command(name='helpme')
async def helpme_command(ctx):
    """عرض قائمة المساعدة الرئيسية"""
    print(f"[DEBUG] تم استدعاء أمر helpme بواسطة {ctx.author}")
    
    embed = discord.Embed(
        title="🔥 أهلاً وسهلاً بك في FG CLAN Bot 🔥",
        description="**مرحباً بك في بوت FG CLAN الرسمي!** 🎮\n\n" +
                   "🌟 **اختر الفئة المطلوبة من القائمة المنسدلة أدناه:**\n\n" +
                   "⚡ **أوامر الإدارة** - للمدراء والمشرفين\n" +
                   "🎯 **الأوامر العامة** - متاحة للجميع\n" +
                   "🏆 **أوامر الكلان** - خاصة بأعضاء الكلان\n" +
                   "🎵 **أوامر الأغاني** - تشغيل الموسيقى\n\n" +
                   "💫 **استمتع بتجربة رائعة مع بوتنا المتطور!**",
        color=0xff6600
    )
    embed.set_thumbnail(url=ctx.guild.icon.url if ctx.guild.icon else bot.user.display_avatar.url)
    embed.set_footer(text="🔥 FG CLAN Bot PREMIUM | DEV: JOE 👑 | أفضل بوت كلان في الديسكورد", icon_url=ctx.guild.icon.url if ctx.guild.icon else bot.user.display_avatar.url)
    
    view = HelpMenuView()
    await ctx.reply(embed=embed, view=view)
    print(f"[DEBUG] تم إرسال قائمة المساعدة الرئيسية بنجاح")

# ==================== أمر الكلان بالشريط المنسدل ====================

# شريط اختيار أوامر الكلان
class ClanSelectMenu(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="🎮 بطاقات اللاعبين",
                value="players",
                description="إدارة بطاقات اللاعبين والبحث",
                emoji="🎮"
            ),
            discord.SelectOption(
                label="⚠️ التحذيرات",
                value="warnings",
                description="إدارة تحذيرات الأعضاء",
                emoji="⚠️"
            ),
            discord.SelectOption(
                label="👥 نظام الفرق",
                value="teams",
                description="إنشاء وإدارة الفرق",
                emoji="👥"
            ),
            discord.SelectOption(
                label="📢 الخط التلقائي",
                value="auto_line",
                description="إرسال رسائل لعدة قنوات",
                emoji="📢"
            ),
            discord.SelectOption(
                label="🏋️ التدريب",
                value="training",
                description="تذكيرات ونصائح التدريب",
                emoji="🏋️"
            )
        ]
        
        super().__init__(
            placeholder="اختر فئة أوامر الكلان التي تريد عرضها...",
            min_values=1,
            max_values=1,
            options=options
        )
    
    async def callback(self, interaction: discord.Interaction):
        selected_value = self.values[0]
        
        if selected_value == "players":
            embed = discord.Embed(
                title="🎮⭐ نظام بطاقات اللاعبين المتطور ⭐🎮",
                description="╔══════════════════════════════════════╗\n"
                           "║    🏆 **إدارة بطاقات اللاعبين** 🏆    ║\n"
                           "║      **والبحث المتقدم**            ║\n"
                           "╚══════════════════════════════════════╝\n\n"
                           "⭐ **نظام شامل لإدارة ملفات اللاعبين وإحصائياتهم** ⭐",
                color=0x4169e1
            )

            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!creatcard` - إنشاء بطاقة لاعب جديدة\n`!profile [@عضو]` - عرض بطاقة لاعب\n`!deletecard` - حذف بطاقتك\n`!findplayer [معرف]` - البحث عن لاعب بالمعرف\n`!playerslist` - عرض قائمة جميع اللاعبين",
                inline=False
            )
            embed.set_footer(text="🎮 نظام بطاقات اللاعبين | 💎 PREMIUM SYSTEM | DEV: JOE 👑")
            
        elif selected_value == "warnings":
            embed = discord.Embed(
                title="⚠️🚨 نظام التحذيرات المتقدم 🚨⚠️",
                description="╔══════════════════════════════════════╗\n"
                           "║     🚨 **إدارة التحذيرات** 🚨       ║\n"
                           "║    **والانضباط في الكلان**        ║\n"
                           "╚══════════════════════════════════════╝\n\n"
                           "🔥 **نظام عادل وشفاف لإدارة سلوك الأعضاء** 🔥",
                color=0xff6347
            )

            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!warn [@عضو] [سبب]` - إعطاء تحذير لعضو\n`!warnings [@عضو]` - عرض تحذيرات عضو\n`!clearwarnings [@عضو]` - مسح جميع تحذيرات عضو",
                inline=False
            )
            embed.set_footer(text="⚠️ نظام التحذيرات | 💎 PREMIUM MODERATION | DEV: JOE 👑")
            
        elif selected_value == "teams":
            embed = discord.Embed(
                title="👥⚔️ نظام الفرق الاحترافي ⚔️👥",
                description="╔══════════════════════════════════════╗\n"
                           "║      🤝 **إنشاء وإدارة الفرق** 🤝      ║\n"
                           "║     **والتنافس بين الأعضاء**        ║\n"
                           "╚══════════════════════════════════════╝\n\n"
                           "⚔️ **كون فريقك وتحدى الآخرين في معارك ملحمية!** ⚔️",
                color=0x32cd32
            )

            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!teammenu` - قائمة الفرق التفاعلية\n`!createteam [اسم الفريق]` - إنشاء فريق جديد\n`!jointeam [اسم الفريق]` - الانضمام لفريق\n`!leaveteam` - مغادرة الفريق الحالي\n`!teaminfo [اسم الفريق]` - معلومات فريق",
                inline=False
            )
            embed.set_footer(text="👥 نظام الفرق | 💎 PREMIUM TEAMS | DEV: JOE 👑")
            
        elif selected_value == "auto_line":
            embed = discord.Embed(
                title="📢🚀 نظام الخط التلقائي الذكي 🚀📢",
                description="╔══════════════════════════════════════╗\n"
                           "║    📡 **إرسال رسائل متعددة** 📡      ║\n"
                           "║      **لقنوات مختلفة تلقائياً**       ║\n"
                           "╚══════════════════════════════════════╝\n\n"
                           "🚀 **وصل رسائلك لجميع القنوات بضغطة واحدة!** 🚀",
                color=0xff4500
            )

            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!خط` - عرض خط الكلان الرسمي\n`!خط [رسالة]` - إرسال رسالة للخط التلقائي\n`!setupautoline` - إعداد قنوات الخط التلقائي",
                inline=False
            )
            embed.set_footer(text="📢 نظام الخط التلقائي | 💎 PREMIUM AUTO-LINE | DEV: JOE 👑")
            
        elif selected_value == "training":
            embed = discord.Embed(
                title="🏋️💪 نظام التدريب المتطور 💪🏋️",
                description="╔══════════════════════════════════════╗\n"
                           "║     💪 **تذكيرات التدريب** 💪       ║\n"
                           "║      **ونصائح التطوير**            ║\n"
                           "╚══════════════════════════════════════╝\n\n"
                           "🎯 **طور مهاراتك وكن الأفضل في الكلان!** 🎯",
                color=0x8a2be2
            )

            embed.add_field(
                name="📋 الأوامر الأساسية",
                value="`!setuptrainreminder` - إعداد تذكير التدريب\n`!sendtrainreminder` - إرسال تذكير التدريب يدوياً\n`!traininginfo` - معلومات التدريب القادم",
                inline=False
            )
            embed.set_footer(text="🏋️ نظام التدريب | 💎 PREMIUM TRAINING | DEV: JOE 👑")
        
        view = BackToClanMenuView()
        await interaction.response.edit_message(embed=embed, view=view)

class ClanMenuView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(ClanSelectMenu())

class BackToClanMenuView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
    
    @discord.ui.button(label="⬅️ العودة لقائمة الكلان", style=discord.ButtonStyle.primary)
    async def back_to_clan(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="📋🎯 قائمة أوامر FG CLAN Bot المتطورة 🎯📋",
            description="╔══════════════════════════════════════╗\n"
                       "║       🎯 **الفئات المتاحة** 🎯       ║\n"
                       "║    **لأعضاء الكلان المميزين**       ║\n"
                       "╚══════════════════════════════════════╝\n\n"
                       "🎮 **بطاقات اللاعبين** - إدارة بطاقات اللاعبين والبحث المتقدم\n"
                       "⚠️ **التحذيرات** - نظام إدارة تحذيرات الأعضاء\n"
                       "👥 **نظام الفرق** - إنشاء وإدارة الفرق والتنافس\n"
                       "📢 **الخط التلقائي** - إرسال رسائل لعدة قنوات تلقائياً\n"
                       "🏋️ **التدريب** - تذكيرات ونصائح التطوير والتدريب\n\n"
                       "🔥 **اختر الفئة من الشريط أدناه للبدء!** 🔥",
            color=0x32cd32
        )
        embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else interaction.client.user.display_avatar.url)
        # تم إزالة الصورة المتحركة
        embed.set_footer(text="🏆 FG CLAN Bot PREMIUM | DEV: JOE 👑 | نظام إدارة الكلان الأفضل", icon_url=interaction.guild.icon.url if interaction.guild.icon else interaction.client.user.display_avatar.url)
        
        view = ClanMenuView()
        await interaction.response.edit_message(embed=embed, view=view)

@bot.command(name='clan')
async def clan_command(ctx):
    """عرض قائمة أوامر FG CLAN Bot"""
    print(f"[DEBUG] تم استدعاء أمر clan بواسطة {ctx.author}")
    
    embed = discord.Embed(
        title="🏆 أوامر FG CLAN المتطورة 🏆",
        description="**مرحباً بك في قائمة أوامر الكلان الحصرية!** ⚡\n\n" +
                   "🎮 **هذه الأوامر مخصصة لأعضاء الكلان المميزين**\n\n" +
                   "📋 **الفئات المتاحة:**\n" +
                   "🃏 **بطاقات اللاعبين** - إنشاء وإدارة البطاقات\n" +
                   "⚠️ **التحذيرات** - نظام إدارة التحذيرات\n" +
                   "👥 **نظام الفرق** - إنشاء وإدارة الفرق\n" +
                   "📢 **الخط التلقائي** - إرسال رسائل متعددة\n" +
                   "🏋️ **التدريب** - تذكيرات ونصائح التطوير\n\n" +
                   "🔥 **اختر الفئة من القائمة أدناه للبدء!**",
        color=0x32cd32
    )
    embed.set_thumbnail(url=ctx.guild.icon.url if ctx.guild.icon else bot.user.display_avatar.url)
    # تم إزالة الصورة المتحركة
    embed.set_footer(text="🔥⚔️ FG CLAN مملكة المحاربين الأسطوريين ⚔️🔥 | DEV: JOE 👑", icon_url=ctx.guild.icon.url if ctx.guild.icon else bot.user.display_avatar.url)
    
    view = ClanMenuView()
    await ctx.reply(embed=embed, view=view)
    print(f"[DEBUG] تم إرسال قائمة أوامر الكلان بنجاح")

# ==================== الأوامر الإدارية الاحترافية ====================

@bot.command(name='ban')
@commands.has_permissions(ban_members=True)
async def ban_member(ctx, member: discord.Member = None, *, reason="لم يتم تحديد سبب"):
    """حظر عضو من السيرفر"""
    if member is None:
        embed = discord.Embed(
            title="❌ خطأ في الاستخدام",
            description="**الاستخدام الصحيح:**\n`!ban @العضو [السبب]`\n\n**مثال:**\n`!ban @User مخالفة القوانين`",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if member.top_role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
        embed = discord.Embed(
            title="❌ صلاحيات غير كافية",
            description="لا يمكنك حظر عضو له رتبة أعلى أو مساوية لرتبتك!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        # إرسال رسالة خاصة للعضو المحظور
        try:
            dm_embed = discord.Embed(
                title="🚫 تم حظرك من السيرفر",
                description=f"**السيرفر:** {ctx.guild.name}\n**السبب:** {reason}\n**بواسطة:** {ctx.author.mention}",
                color=0xff0000
            )
            await member.send(embed=dm_embed)
        except:
            pass
        
        # حظر العضو
        await member.ban(reason=f"بواسطة {ctx.author} | {reason}")
        
        # رسالة التأكيد
        embed = discord.Embed(
            title="🚫 تم حظر العضو بنجاح",
            color=0xff0000
        )
        embed.add_field(name="👤 العضو", value=f"{member.mention}\n`{member}`", inline=True)
        embed.add_field(name="👮 المشرف", value=f"{ctx.author.mention}", inline=True)
        embed.add_field(name="📝 السبب", value=reason, inline=False)
        embed.set_footer(text=f"ID: {member.id}")
        embed.timestamp = ctx.message.created_at
        
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في الحظر",
            description="ليس لدي صلاحيات كافية لحظر هذا العضو!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='kick')
@commands.has_permissions(kick_members=True)
async def kick_member(ctx, member: discord.Member = None, *, reason="لم يتم تحديد سبب"):
    """طرد عضو من السيرفر"""
    if member is None:
        embed = discord.Embed(
            title="❌ خطأ في الاستخدام",
            description="**الاستخدام الصحيح:**\n`!kick @العضو [السبب]`\n\n**مثال:**\n`!kick @User إزعاج الأعضاء`",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if member.top_role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
        embed = discord.Embed(
            title="❌ صلاحيات غير كافية",
            description="لا يمكنك طرد عضو له رتبة أعلى أو مساوية لرتبتك!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        # إرسال رسالة خاصة للعضو المطرود
        try:
            dm_embed = discord.Embed(
                title="👢 تم طردك من السيرفر",
                description=f"**السيرفر:** {ctx.guild.name}\n**السبب:** {reason}\n**بواسطة:** {ctx.author.mention}",
                color=0xff9900
            )
            await member.send(embed=dm_embed)
        except:
            pass
        
        # طرد العضو
        await member.kick(reason=f"بواسطة {ctx.author} | {reason}")
        
        # رسالة التأكيد
        embed = discord.Embed(
            title="👢 تم طرد العضو بنجاح",
            color=0xff9900
        )
        embed.add_field(name="👤 العضو", value=f"{member.mention}\n`{member}`", inline=True)
        embed.add_field(name="👮 المشرف", value=f"{ctx.author.mention}", inline=True)
        embed.add_field(name="📝 السبب", value=reason, inline=False)
        embed.set_footer(text=f"ID: {member.id}")
        embed.timestamp = ctx.message.created_at
        
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في الطرد",
            description="ليس لدي صلاحيات كافية لطرد هذا العضو!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='mute')
@commands.has_permissions(manage_roles=True)
async def mute_member(ctx, member: discord.Member = None, time: str = None, *, reason="لم يتم تحديد سبب"):
    """كتم عضو لفترة محددة"""
    if member is None:
        embed = discord.Embed(
            title="❌ خطأ في الاستخدام",
            description="**الاستخدام الصحيح:**\n`!mute @العضو [الوقت] [السبب]`\n\n**أمثلة:**\n`!mute @User 10m سبام`\n`!mute @User 1h مخالفة القوانين`\n`!mute @User 1d سلوك غير لائق`",
            color=0xff0000
        )
        embed.add_field(name="📝 تنسيق الوقت", value="`s` = ثواني\n`m` = دقائق\n`h` = ساعات\n`d` = أيام", inline=False)
        await ctx.send(embed=embed)
        return
    
    # البحث عن رول الكتم أو إنشاؤه
    mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
    if not mute_role:
        try:
            mute_role = await ctx.guild.create_role(name="Muted", color=discord.Color.dark_grey())
            for channel in ctx.guild.channels:
                await channel.set_permissions(mute_role, send_messages=False, speak=False)
        except discord.Forbidden:
            embed = discord.Embed(
                title="❌ فشل في إنشاء رول الكتم",
                description="ليس لدي صلاحيات كافية لإنشاء رول الكتم!",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
    
    # تحويل الوقت
    duration_seconds = 0
    if time:
        try:
            if time.endswith('s'):
                duration_seconds = int(time[:-1])
            elif time.endswith('m'):
                duration_seconds = int(time[:-1]) * 60
            elif time.endswith('h'):
                duration_seconds = int(time[:-1]) * 3600
            elif time.endswith('d'):
                duration_seconds = int(time[:-1]) * 86400
            else:
                duration_seconds = int(time) * 60  # افتراضي بالدقائق
        except ValueError:
            duration_seconds = 600  # 10 دقائق افتراضي
    else:
        duration_seconds = 600  # 10 دقائق افتراضي
    
    try:
        # إضافة رول الكتم
        await member.add_roles(mute_role, reason=f"بواسطة {ctx.author} | {reason}")
        
        # رسالة التأكيد
        embed = discord.Embed(
            title="🔇 تم كتم العضو بنجاح",
            color=0xff9900
        )
        embed.add_field(name="👤 العضو", value=f"{member.mention}\n`{member}`", inline=True)
        embed.add_field(name="👮 المشرف", value=f"{ctx.author.mention}", inline=True)
        embed.add_field(name="⏰ المدة", value=f"{time or '10m'}", inline=True)
        embed.add_field(name="📝 السبب", value=reason, inline=False)
        embed.set_footer(text=f"ID: {member.id}")
        embed.timestamp = ctx.message.created_at
        
        await ctx.send(embed=embed)
        
        # إزالة الكتم تلقائياً بعد انتهاء المدة
        await asyncio.sleep(duration_seconds)
        try:
            await member.remove_roles(mute_role, reason="انتهت مدة الكتم")
            
            unmute_embed = discord.Embed(
                title="🔊 تم إلغاء كتم العضو تلقائياً",
                description=f"تم إلغاء كتم {member.mention} بعد انتهاء المدة المحددة",
                color=0x00ff00
            )
            await ctx.send(embed=unmute_embed)
        except:
            pass
            
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في الكتم",
            description="ليس لدي صلاحيات كافية لكتم هذا العضو!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='unmute')
@commands.has_permissions(manage_roles=True)
async def unmute_member(ctx, member: discord.Member = None):
    """إلغاء كتم عضو"""
    if member is None:
        embed = discord.Embed(
            title="❌ خطأ في الاستخدام",
            description="**الاستخدام الصحيح:**\n`!unmute @العضو`",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
    if not mute_role or mute_role not in member.roles:
        embed = discord.Embed(
            title="❌ العضو غير مكتوم",
            description="هذا العضو ليس مكتوماً حالياً!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        await member.remove_roles(mute_role, reason=f"تم إلغاء الكتم بواسطة {ctx.author}")
        
        embed = discord.Embed(
            title="🔊 تم إلغاء كتم العضو بنجاح",
            color=0x00ff00
        )
        embed.add_field(name="👤 العضو", value=f"{member.mention}\n`{member}`", inline=True)
        embed.add_field(name="👮 المشرف", value=f"{ctx.author.mention}", inline=True)
        embed.set_footer(text=f"ID: {member.id}")
        embed.timestamp = ctx.message.created_at
        
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في إلغاء الكتم",
            description="ليس لدي صلاحيات كافية لإلغاء كتم هذا العضو!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

# ==================== الأوامر العامة الاحترافية ====================

@bot.command(name='serverinfo', aliases=['server'])
async def server_info(ctx):
    """عرض معلومات السيرفر"""
    guild = ctx.guild
    
    # حساب الإحصائيات
    total_members = guild.member_count
    online_members = sum(1 for member in guild.members if member.status != discord.Status.offline)
    bot_count = sum(1 for member in guild.members if member.bot)
    human_count = total_members - bot_count
    
    # حساب القنوات
    text_channels = len(guild.text_channels)
    voice_channels = len(guild.voice_channels)
    categories = len(guild.categories)
    
    embed = discord.Embed(
        title=f"📊 معلومات سيرفر {guild.name}",
        color=0x00ff00
    )
    
    embed.add_field(
        name="👥 الأعضاء",
        value=f"**الإجمالي:** {total_members:,}\n**متصل:** {online_members:,}\n**البشر:** {human_count:,}\n**البوتات:** {bot_count:,}",
        inline=True
    )
    
    embed.add_field(
        name="📺 القنوات",
        value=f"**النصية:** {text_channels}\n**الصوتية:** {voice_channels}\n**الفئات:** {categories}\n**الإجمالي:** {text_channels + voice_channels}",
        inline=True
    )
    
    embed.add_field(
        name="🏆 معلومات أخرى",
        value=f"**الأدوار:** {len(guild.roles)}\n**الإيموجي:** {len(guild.emojis)}\n**البوست:** {guild.premium_subscription_count}\n**المستوى:** {guild.premium_tier}",
        inline=True
    )
    
    embed.add_field(
        name="👑 المالك",
        value=f"{guild.owner.mention}\n`{guild.owner}`",
        inline=True
    )
    
    embed.add_field(
        name="📅 تاريخ الإنشاء",
        value=f"{guild.created_at.strftime('%Y-%m-%d')}\n({(datetime.now() - guild.created_at.replace(tzinfo=None)).days} يوم)",
        inline=True
    )
    
    embed.add_field(
        name="🆔 معرف السيرفر",
        value=f"`{guild.id}`",
        inline=True
    )
    
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    
    embed.set_footer(text=f"تم الطلب بواسطة {ctx.author.display_name}")
    embed.timestamp = ctx.message.created_at
    
    await ctx.send(embed=embed)

@bot.command(name='userinfo', aliases=['user', 'whois'])
async def user_info(ctx, member: discord.Member = None):
    """عرض معلومات عضو"""
    member = member or ctx.author
    
    # حساب الوقت منذ الانضمام
    joined_days = (datetime.now() - member.joined_at.replace(tzinfo=None)).days if member.joined_at else 0
    created_days = (datetime.now() - member.created_at.replace(tzinfo=None)).days
    
    embed = discord.Embed(
        title=f"👤 معلومات {member.display_name}",
        color=member.color if member.color != discord.Color.default() else 0x00ff00
    )
    
    embed.add_field(
        name="📝 الاسم الكامل",
        value=f"{member}\n`{member.id}`",
        inline=True
    )
    
    embed.add_field(
        name="📅 تاريخ الإنشاء",
        value=f"{member.created_at.strftime('%Y-%m-%d')}\n({created_days} يوم)",
        inline=True
    )
    
    embed.add_field(
        name="📥 تاريخ الانضمام",
        value=f"{member.joined_at.strftime('%Y-%m-%d') if member.joined_at else 'غير معروف'}\n({joined_days} يوم)",
        inline=True
    )
    
    # الحالة
    status_emoji = {
        discord.Status.online: "🟢 متصل",
        discord.Status.idle: "🟡 خامل",
        discord.Status.dnd: "🔴 مشغول",
        discord.Status.offline: "⚫ غير متصل"
    }
    
    embed.add_field(
        name="📊 الحالة",
        value=status_emoji.get(member.status, "❓ غير معروف"),
        inline=True
    )
    
    embed.add_field(
        name="🎭 الأدوار",
        value=f"{len(member.roles) - 1} دور" + (f"\n**الأعلى:** {member.top_role.mention}" if len(member.roles) > 1 else ""),
        inline=True
    )
    
    embed.add_field(
        name="🔧 الصلاحيات",
        value="مدير" if member.guild_permissions.administrator else "عضو عادي",
        inline=True
    )
    
    # معلومات إضافية
    if member.premium_since:
        embed.add_field(
            name="💎 نيترو بوست",
            value=f"منذ {member.premium_since.strftime('%Y-%m-%d')}",
            inline=True
        )
    
    if member.activity:
        activity_type = {
            discord.ActivityType.playing: "🎮 يلعب",
            discord.ActivityType.streaming: "📺 يبث",
            discord.ActivityType.listening: "🎵 يستمع",
            discord.ActivityType.watching: "👀 يشاهد"
        }
        embed.add_field(
            name="🎯 النشاط",
            value=f"{activity_type.get(member.activity.type, '📱')} {member.activity.name}",
            inline=True
        )
    
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"تم الطلب بواسطة {ctx.author.display_name}")
    embed.timestamp = ctx.message.created_at
    
    await ctx.send(embed=embed)

@bot.command(name='avatar', aliases=['av'])
async def avatar(ctx, member: discord.Member = None):
    """عرض صورة عضو"""
    member = member or ctx.author
    
    embed = discord.Embed(
        title=f"🖼️ صورة {member.display_name}",
        color=member.color if member.color != discord.Color.default() else 0x00ff00
    )
    
    embed.set_image(url=member.display_avatar.url)
    embed.add_field(name="🔗 رابط الصورة", value=f"[اضغط هنا]({member.display_avatar.url})", inline=False)
    embed.set_footer(text=f"تم الطلب بواسطة {ctx.author.display_name}")
    
    await ctx.send(embed=embed)

@bot.command(name='ping')
async def ping(ctx):
    """عرض ping البوت"""
    latency = round(bot.latency * 1000)
    
    embed = discord.Embed(
        title="🏓 Ping",
        description=f"**زمن الاستجابة:** {latency}ms",
        color=0x00ff00 if latency < 100 else 0xff9900 if latency < 200 else 0xff0000
    )
    
    # إضافة وصف للسرعة
    if latency < 50:
        embed.add_field(name="📊 التقييم", value="ممتاز 🟢", inline=True)
    elif latency < 100:
        embed.add_field(name="📊 التقييم", value="جيد 🟡", inline=True)
    elif latency < 200:
        embed.add_field(name="📊 التقييم", value="متوسط 🟠", inline=True)
    else:
        embed.add_field(name="📊 التقييم", value="بطيء 🔴", inline=True)
    
    embed.set_footer(text=f"تم الطلب بواسطة {ctx.author.display_name}")
    await ctx.send(embed=embed)

@bot.command(name='clear', aliases=['purge'])
@commands.has_permissions(manage_messages=True)
async def clear_messages(ctx, amount: int = 10):
    """حذف رسائل من القناة"""
    if amount < 1 or amount > 100:
        embed = discord.Embed(
            title="❌ خطأ في العدد",
            description="يجب أن يكون العدد بين 1 و 100",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        deleted = await ctx.channel.purge(limit=amount + 1)  # +1 لحذف أمر clear نفسه
        
        embed = discord.Embed(
            title="🗑️ تم حذف الرسائل",
            description=f"تم حذف {len(deleted) - 1} رسالة بنجاح",
            color=0x00ff00
        )
        embed.set_footer(text=f"بواسطة {ctx.author.display_name}")
        
        # إرسال رسالة تأكيد وحذفها بعد 5 ثوان
        msg = await ctx.send(embed=embed)
        await asyncio.sleep(5)
        await msg.delete()
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في الحذف",
            description="ليس لدي صلاحيات كافية لحذف الرسائل!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='say')
@commands.has_permissions(manage_messages=True)
async def say(ctx, *, message):
    """جعل البوت يقول رسالة"""
    await ctx.message.delete()  # حذف الأمر
    await ctx.send(message)

@bot.command(name='embed')
@commands.has_permissions(manage_messages=True)
async def create_embed(ctx, title, *, description):
    """إنشاء embed"""
    embed = discord.Embed(
        title=title,
        description=description,
        color=0x00ff00
    )
    embed.set_footer(text=f"بواسطة {ctx.author.display_name}")
    embed.timestamp = ctx.message.created_at
    
    await ctx.message.delete()
    await ctx.send(embed=embed)

# ==================== أوامر إدارة الأدوار ====================

@bot.command(name='addrole')
@commands.has_permissions(manage_roles=True)
async def add_role(ctx, member: discord.Member = None, *, role_name=None):
    """إضافة دور لعضو"""
    if not member or not role_name:
        embed = discord.Embed(
            title="❌ خطأ في الاستخدام",
            description="**الاستخدام الصحيح:**\n`!addrole @العضو اسم_الدور`\n\n**مثال:**\n`!addrole @User VIP`",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    role = discord.utils.get(ctx.guild.roles, name=role_name)
    if not role:
        embed = discord.Embed(
            title="❌ دور غير موجود",
            description=f"الدور `{role_name}` غير موجود في السيرفر!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
        embed = discord.Embed(
            title="❌ صلاحيات غير كافية",
            description="لا يمكنك إضافة دور أعلى من رتبتك!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        await member.add_roles(role)
        embed = discord.Embed(
            title="✅ تم إضافة الدور",
            description=f"تم إضافة دور **{role.name}** للعضو {member.mention} بنجاح!",
            color=0x00ff00
        )
        embed.set_footer(text=f"بواسطة {ctx.author.display_name}")
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في إضافة الدور",
            description="ليس لدي صلاحيات كافية لإضافة هذا الدور!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='removerole')
@commands.has_permissions(manage_roles=True)
async def remove_role(ctx, member: discord.Member = None, *, role_name=None):
    """إزالة دور من عضو"""
    if not member or not role_name:
        embed = discord.Embed(
            title="❌ خطأ في الاستخدام",
            description="**الاستخدام الصحيح:**\n`!removerole @العضو اسم_الدور`\n\n**مثال:**\n`!removerole @User VIP`",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    role = discord.utils.get(ctx.guild.roles, name=role_name)
    if not role:
        embed = discord.Embed(
            title="❌ دور غير موجود",
            description=f"الدور `{role_name}` غير موجود في السيرفر!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if role not in member.roles:
        embed = discord.Embed(
            title="❌ الدور غير موجود",
            description=f"العضو {member.mention} لا يملك دور **{role.name}**!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        await member.remove_roles(role)
        embed = discord.Embed(
            title="✅ تم إزالة الدور",
            description=f"تم إزالة دور **{role.name}** من العضو {member.mention} بنجاح!",
            color=0x00ff00
        )
        embed.set_footer(text=f"بواسطة {ctx.author.display_name}")
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في إزالة الدور",
            description="ليس لدي صلاحيات كافية لإزالة هذا الدور!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='roles')
async def list_roles(ctx, member: discord.Member = None):
    """عرض أدوار عضو أو جميع أدوار السيرفر"""
    if member:
        roles = [role.mention for role in member.roles[1:]]  # تجاهل دور @everyone
        if not roles:
            embed = discord.Embed(
                title=f"🎭 أدوار {member.display_name}",
                description="هذا العضو لا يملك أي أدوار خاصة.",
                color=0x00ff00
            )
        else:
            embed = discord.Embed(
                title=f"🎭 أدوار {member.display_name}",
                description=f"**عدد الأدوار:** {len(roles)}\n\n" + " • ".join(roles),
                color=member.color if member.color != discord.Color.default() else 0x00ff00
            )
        embed.set_thumbnail(url=member.display_avatar.url)
    else:
        roles = [f"`{role.name}`" for role in ctx.guild.roles[1:]]  # تجاهل دور @everyone
        roles_text = "\n".join(roles) if len("\n".join(roles)) < 1000 else "\n".join(roles[:20]) + f"\n... و {len(roles) - 20} دور آخر"
        
        embed = discord.Embed(
            title=f"🎭 أدوار سيرفر {ctx.guild.name}",
            description=f"**إجمالي الأدوار:** {len(roles)}\n\n{roles_text}",
            color=0x00ff00
        )
    
    embed.set_footer(text=f"تم الطلب بواسطة {ctx.author.display_name}")
    await ctx.send(embed=embed)

# ==================== أوامر إضافية احترافية ====================

@bot.command(name='slowmode')
@commands.has_permissions(manage_channels=True)
async def slowmode(ctx, seconds: int = 0):
    """تفعيل أو إلغاء الوضع البطيء للقناة"""
    if seconds < 0 or seconds > 21600:  # Discord limit is 6 hours
        embed = discord.Embed(
            title="❌ خطأ في القيمة",
            description="يجب أن تكون القيمة بين 0 و 21600 ثانية (6 ساعات)!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        await ctx.channel.edit(slowmode_delay=seconds)
        
        if seconds == 0:
            embed = discord.Embed(
                title="✅ تم إلغاء الوضع البطيء",
                description=f"تم إلغاء الوضع البطيء من قناة {ctx.channel.mention}",
                color=0x00ff00
            )
        else:
            embed = discord.Embed(
                title="✅ تم تفعيل الوضع البطيء",
                description=f"تم تعيين الوضع البطيء لـ **{seconds}** ثانية في قناة {ctx.channel.mention}",
                color=0x00ff00
            )
        
        embed.set_footer(text=f"بواسطة {ctx.author.display_name}")
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في تعديل القناة",
            description="ليس لدي صلاحيات كافية لتعديل هذه القناة!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='lock')
@commands.has_permissions(manage_channels=True)
async def lock_channel(ctx, channel: discord.TextChannel = None):
    """قفل قناة نصية"""
    channel = channel or ctx.channel
    
    try:
        overwrite = channel.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = False
        await channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
        
        embed = discord.Embed(
            title="🔒 تم قفل القناة",
            description=f"تم قفل قناة {channel.mention} بنجاح!\nلن يتمكن الأعضاء من إرسال رسائل.",
            color=0xff9900
        )
        embed.set_footer(text=f"بواسطة {ctx.author.display_name}")
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في قفل القناة",
            description="ليس لدي صلاحيات كافية لقفل هذه القناة!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='unlock')
@commands.has_permissions(manage_channels=True)
async def unlock_channel(ctx, channel: discord.TextChannel = None):
    """إلغاء قفل قناة نصية"""
    channel = channel or ctx.channel
    
    try:
        overwrite = channel.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = None  # Reset to default
        await channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
        
        embed = discord.Embed(
            title="🔓 تم إلغاء قفل القناة",
            description=f"تم إلغاء قفل قناة {channel.mention} بنجاح!\nيمكن للأعضاء إرسال رسائل الآن.",
            color=0x00ff00
        )
        embed.set_footer(text=f"بواسطة {ctx.author.display_name}")
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في إلغاء قفل القناة",
            description="ليس لدي صلاحيات كافية لإلغاء قفل هذه القناة!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='nickname', aliases=['nick'])
@commands.has_permissions(manage_nicknames=True)
async def change_nickname(ctx, member: discord.Member = None, *, nickname=None):
    """تغيير لقب عضو"""
    if not member:
        embed = discord.Embed(
            title="❌ خطأ في الاستخدام",
            description="**الاستخدام الصحيح:**\n`!nickname @العضو اللقب_الجديد`\n`!nickname @العضو reset` - لإزالة اللقب",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if member.top_role >= ctx.author.top_role and ctx.author != ctx.guild.owner:
        embed = discord.Embed(
            title="❌ صلاحيات غير كافية",
            description="لا يمكنك تغيير لقب عضو له رتبة أعلى أو مساوية لرتبتك!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    old_nick = member.display_name
    
    try:
        if nickname and nickname.lower() == "reset":
            await member.edit(nick=None)
            embed = discord.Embed(
                title="✅ تم إزالة اللقب",
                description=f"تم إزالة لقب {member.mention}\n**اللقب السابق:** {old_nick}",
                color=0x00ff00
            )
        else:
            await member.edit(nick=nickname)
            embed = discord.Embed(
                title="✅ تم تغيير اللقب",
                description=f"تم تغيير لقب {member.mention}\n**من:** {old_nick}\n**إلى:** {nickname or member.name}",
                color=0x00ff00
            )
        
        embed.set_footer(text=f"بواسطة {ctx.author.display_name}")
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        embed = discord.Embed(
            title="❌ فشل في تغيير اللقب",
            description="ليس لدي صلاحيات كافية لتغيير لقب هذا العضو!",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='test')
async def test_command(ctx):
    """أمر اختبار بسيط"""
    print(f"[DEBUG] تم استدعاء أمر test بواسطة {ctx.author}")
    await ctx.send("✅ البوت يعمل بشكل صحيح!")
    print(f"[DEBUG] تم إرسال رسالة الاختبار بنجاح")

@bot.command(name='creatcard')
async def create_player_card(ctx):
    """إنشاء بطاقة لاعب جديدة - مخصص لأعضاء الكلان فقط"""
    # التحقق من رول الكلان
    clan_role_id = ROLES.get('CLAN_ROLE', 1203378742202732625)  # معرف رول الكلان
    clan_role = ctx.guild.get_role(clan_role_id)
    
    if not clan_role or clan_role not in ctx.author.roles:
        embed = discord.Embed(
            title="❌ غير مسموح!",
            description="هذا الأمر مخصص لأعضاء الكلان فقط!\n\nيجب أن يكون لديك رول الكلان لاستخدام هذا الأمر.",
            color=0xff0000
        )
        embed.set_footer(text="FG CLAN Bot | نظام بطاقات اللاعبين")
        await ctx.send(embed=embed)
        return
    
    user_id = str(ctx.author.id)
    
    if user_id in player_cards:
        embed = discord.Embed(
            title="❌ لديك بطاقة بالفعل!",
            description="لديك بطاقة لاعب بالفعل. استخدم `!profile` لعرضها أو `!deletecard` لحذفها.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    # إرسال modal للمستخدم
    modal = CreatePlayerCardModal()
    
    # إنشاء view مؤقت لإرسال modal
    class ModalView(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=60)
        
        @discord.ui.button(label="📝 إنشاء بطاقة لاعب", style=discord.ButtonStyle.primary)
        async def create_card_button(self, interaction: discord.Interaction, button: discord.ui.Button):
            if interaction.user.id != ctx.author.id:
                await interaction.response.send_message("❌ هذا الزر مخصص لك فقط!", ephemeral=True)
                return
            await interaction.response.send_modal(modal)
    
    embed = discord.Embed(
        title="📝 إنشاء بطاقة لاعب جديدة",
        description="اضغط على الزر أدناه لبدء إنشاء بطاقة اللاعب الخاصة بك",
        color=0x00ff00
    )
    embed.set_footer(text="FG CLAN Discord Bot • Player Card Creation")
    
    view = ModalView()
    await ctx.send(embed=embed, view=view)

@bot.command(name='profile')
async def show_profile(ctx, member: discord.Member = None):
    """عرض بطاقة اللاعب"""
    target_member = member or ctx.author
    user_id = str(target_member.id)
    
    if user_id not in player_cards:
        embed = discord.Embed(
            title="❌ لا توجد بطاقة!",
            description=f"لا توجد بطاقة لاعب لـ {target_member.mention}\nاستخدم `!creatcard` لإنشاء بطاقة جديدة",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    card = player_cards[user_id]
    
    embed = discord.Embed(
        title="🎮 بطاقة اللاعب",
        color=0x00ff00
    )
    embed.add_field(name="🆔 معرف اللاعب", value=f"`{card['player_id']}`", inline=True)
    embed.add_field(name="👤 الاسم", value=card['name'], inline=True)
    embed.add_field(name="🎮 ID اللعبة", value=card['game_id'], inline=True)
    embed.add_field(name="🎂 العمر", value=f"{card['age']} سنة", inline=True)
    embed.add_field(name="📱 الجهاز", value=card['device'], inline=True)
    embed.add_field(name="🖥️ الفريمات", value=f"{card['frames']} FPS", inline=True)
    embed.add_field(name="⚔️ المركز", value=card['team_role'], inline=True)
    embed.add_field(name="📅 تاريخ الإنشاء", value=card['created_at'].split(' ')[0], inline=True)
    embed.add_field(name="💬 Discord", value=target_member.mention, inline=True)
    
    embed.set_footer(text="FG CLAN Discord Bot • Player Card System")
    embed.set_thumbnail(url=target_member.display_avatar.url)
    
    await ctx.send(embed=embed)

@bot.command(name='deletecard')
async def delete_player_card(ctx, member: discord.Member = None):
    """حذف بطاقة اللاعب"""
    target_member = member or ctx.author
    user_id = str(target_member.id)
    
    if member and member != ctx.author:
        if not ctx.author.guild_permissions.administrator:
            embed = discord.Embed(
                title="❌ ليس لديك صلاحية!",
                description="تحتاج صلاحيات المدير لحذف بطاقات الآخرين.",
                color=0xff0000
            )
            await ctx.send(embed=embed)
            return
    
    if user_id not in player_cards:
        embed = discord.Embed(
            title="❌ لا توجد بطاقة!",
            description=f"لا توجد بطاقة لاعب لـ {target_member.mention}",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    deleted_card = player_cards[user_id]
    del player_cards[user_id]
    save_player_cards()
    
    embed = discord.Embed(
        title="✅ تم حذف البطاقة!",
        description=f"تم حذف بطاقة اللاعب لـ {target_member.mention} بنجاح",
        color=0x00ff00
    )
    embed.add_field(name="🆔 معرف اللاعب المحذوف", value=f"`{deleted_card['player_id']}`", inline=True)
    embed.add_field(name="👤 الاسم", value=deleted_card['name'], inline=True)
    embed.add_field(name="🗑️ حذف بواسطة", value=ctx.author.mention, inline=True)
    
    await ctx.send(embed=embed)



@bot.command(name='warn')
async def warn_member(ctx, member: discord.Member, *, reason="لا يوجد سبب محدد"):
    """إعطاء تحذير لعضو"""
    if not ctx.author.guild_permissions.kick_members:
        await ctx.send("❌ تحتاج صلاحيات المشرف لإعطاء تحذيرات!")
        return
    
    user_id = str(member.id)
    
    if user_id not in warnings:
        warnings[user_id] = []
    
    warning_data = {
        'reason': reason,
        'moderator': ctx.author.display_name,
        'moderator_id': str(ctx.author.id),
        'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'guild_id': str(ctx.guild.id)
    }
    
    warnings[user_id].append(warning_data)
    save_warnings()
    
    warning_count = len(warnings[user_id])
    
    # إعطاء رول التحذير حسب عدد التحذيرات
    warning_roles = {
        1: ROLES.get('WARNING_1', 1204591004682817536),  # أول تحذير
        2: ROLES.get('WARNING_2', 1204591105329598466),  # ثاني تحذير
        3: ROLES.get('WARNING_3', 1244206146919727115)   # ثالث تحذير
    }
    
    # إزالة أدوار التحذيرات السابقة وإضافة الجديد
    try:
        # إزالة جميع أدوار التحذيرات السابقة
        roles_to_remove = []
        for role_id in warning_roles.values():
            role = ctx.guild.get_role(role_id)
            if role and role in member.roles:
                roles_to_remove.append(role)
        
        if roles_to_remove:
            await member.remove_roles(*roles_to_remove)
        
        # إضافة رول التحذير الجديد
        if warning_count in warning_roles:
            new_warning_role = ctx.guild.get_role(warning_roles[warning_count])
            if new_warning_role:
                await member.add_roles(new_warning_role)
                print(f"[WARNING ROLE] تم إعطاء رول التحذير رقم {warning_count} لـ {member.display_name}")
        
        # إذا كان عدد التحذيرات أكثر من 3، إعطاء رول التحذير الثالث
        elif warning_count > 3:
            third_warning_role = ctx.guild.get_role(warning_roles[3])
            if third_warning_role:
                await member.add_roles(third_warning_role)
                print(f"[WARNING ROLE] تم إعطاء رول التحذير الثالث لـ {member.display_name} (عدد التحذيرات: {warning_count})")
                
    except Exception as e:
        print(f"[ERROR] خطأ في إعطاء رول التحذير: {e}")
    
    # إرسال رسالة في القناة الحالية
    embed = discord.Embed(
        title="⚠️ تم إعطاء تحذير",
        color=0xff9900
    )
    embed.add_field(name="👤 العضو", value=member.mention, inline=True)
    embed.add_field(name="📝 السبب", value=reason, inline=True)
    embed.add_field(name="👮 المشرف", value=ctx.author.mention, inline=True)
    embed.add_field(name="📊 إجمالي التحذيرات", value=f"{warning_count} تحذير", inline=True)
    embed.add_field(name="📅 التاريخ", value=datetime.now().strftime('%Y-%m-%d %H:%M'), inline=True)
    embed.set_footer(text="FG CLAN Discord Bot • Warning System")
    embed.set_thumbnail(url=member.display_avatar.url)
    
    await ctx.send(embed=embed)
    
    # إرسال التحذير في قناة التحذيرات المخصصة
    warnings_channel_id = CHANNELS.get('WARNINGS_CHANNEL', 1203387871051128852)
    warnings_channel = ctx.guild.get_channel(warnings_channel_id)
    if warnings_channel and warnings_channel.id != ctx.channel.id:
        try:
            await warnings_channel.send(embed=embed)
            print(f"[WARNING] تم إرسال التحذير في قناة التحذيرات: {warnings_channel.name}")
        except Exception as e:
            print(f"[ERROR] خطأ في إرسال التحذير لقناة التحذيرات: {e}")
    
    # إرسال رسالة خاصة للعضو
    try:
        dm_embed = discord.Embed(
            title="⚠️ تحذير من FG CLAN",
            description=f"تم إعطاؤك تحذير في سيرفر **{ctx.guild.name}**",
            color=0xff9900
        )
        dm_embed.add_field(name="📝 السبب", value=reason, inline=False)
        dm_embed.add_field(name="👮 المشرف", value=ctx.author.display_name, inline=True)
        dm_embed.add_field(name="📊 إجمالي تحذيراتك", value=f"{warning_count} تحذير", inline=True)
        dm_embed.add_field(name="⚠️ تنبيه", value="الرجاء الالتزام بقوانين السيرفر لتجنب المزيد من التحذيرات", inline=False)
        dm_embed.set_footer(text="FG CLAN Discord Bot")
        
        await member.send(embed=dm_embed)
        print(f"[WARNING] تم إرسال تحذير لـ {member.display_name} بواسطة {ctx.author.display_name}")
    except discord.Forbidden:
        await ctx.send("⚠️ لم أتمكن من إرسال رسالة خاصة للعضو (الرسائل الخاصة مغلقة)")
    except Exception as e:
        print(f"[ERROR] فشل في إرسال رسالة التحذير الخاصة: {e}")

@bot.command(name='warnings')
async def show_warnings(ctx, member: discord.Member = None):
    """عرض تحذيرات عضو"""
    target_member = member or ctx.author
    user_id = str(target_member.id)
    
    if user_id not in warnings or not warnings[user_id]:
        embed = discord.Embed(
            title="✅ لا توجد تحذيرات",
            description=f"لا توجد تحذيرات مسجلة لـ {target_member.mention}",
            color=0x00ff00
        )
        embed.set_thumbnail(url=target_member.display_avatar.url)
        await ctx.send(embed=embed)
        return
    
    user_warnings = warnings[user_id]
    warning_count = len(user_warnings)
    
    embed = discord.Embed(
        title=f"⚠️ تحذيرات {target_member.display_name}",
        description=f"إجمالي التحذيرات: **{warning_count}**",
        color=0xff9900
    )
    
    for i, warning in enumerate(user_warnings[-5:], 1):  # آخر 5 تحذيرات
        embed.add_field(
            name=f"تحذير #{len(user_warnings) - 5 + i}",
            value=f"**السبب:** {warning['reason']}\n"
                  f"**المشرف:** {warning['moderator']}\n"
                  f"**التاريخ:** {warning['date']}",
            inline=False
        )
    
    if warning_count > 5:
        embed.add_field(
            name="ℹ️ ملاحظة",
            value=f"يتم عرض آخر 5 تحذيرات فقط من أصل {warning_count} تحذير",
            inline=False
        )
    
    embed.set_thumbnail(url=target_member.display_avatar.url)
    embed.set_footer(text="FG CLAN Discord Bot • Warning System")
    
    await ctx.send(embed=embed)

@bot.command(name='clearwarnings')
async def clear_warnings(ctx, member: discord.Member):
    """مسح جميع تحذيرات عضو"""
    if not ctx.author.guild_permissions.administrator:
        await ctx.send("❌ تحتاج صلاحيات المدير لمسح التحذيرات!")
        return
    
    user_id = str(member.id)
    
    if user_id not in warnings or not warnings[user_id]:
        await ctx.send(f"ℹ️ لا توجد تحذيرات لـ {member.mention} لمسحها")
        return
    
    warning_count = len(warnings[user_id])
    warnings[user_id] = []
    save_warnings()
    
    embed = discord.Embed(
        title="✅ تم مسح التحذيرات",
        description=f"تم مسح جميع التحذيرات ({warning_count}) لـ {member.mention}",
        color=0x00ff00
    )
    embed.add_field(name="👮 تم بواسطة", value=ctx.author.mention, inline=True)
    embed.add_field(name="📅 التاريخ", value=datetime.now().strftime('%Y-%m-%d %H:%M'), inline=True)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text="FG CLAN Discord Bot • Warning System")
    
    await ctx.send(embed=embed)
    print(f"[CLEAR_WARNINGS] تم مسح {warning_count} تحذير لـ {member.display_name} بواسطة {ctx.author.display_name}")

@bot.command(name='setuptrainreminder')
async def setup_train_reminder(ctx, *, message="وقت التدريب! جميع أعضاء الكلان مطلوبين للحضور 🏋️"):
    """إعداد رسالة تذكير التدريب"""
    if not ctx.author.guild_permissions.administrator:
        await ctx.send("❌ تحتاج صلاحيات المدير لإعداد تذكير التدريب!")
        return
    
    global train_reminder_settings
    train_reminder_settings = {
        'message': message,
        'channel_id': ctx.channel.id,
        'setup_by': ctx.author.display_name,
        'setup_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    # حفظ الإعدادات
    try:
        with open('train_reminder.json', 'w', encoding='utf-8') as f:
            json.dump(train_reminder_settings, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"خطأ في حفظ إعدادات التدريب: {e}")
    
    embed = discord.Embed(
        title="✅ تم إعداد تذكير التدريب",
        description="تم حفظ إعدادات تذكير التدريب بنجاح",
        color=0x00ff00
    )
    embed.add_field(name="📝 الرسالة", value=message, inline=False)
    embed.add_field(name="📍 القناة", value=ctx.channel.mention, inline=True)
    embed.add_field(name="👤 تم الإعداد بواسطة", value=ctx.author.mention, inline=True)
    embed.set_footer(text="FG CLAN Discord Bot • Training Reminder")
    
    await ctx.send(embed=embed)

@bot.command(name='sendtrainreminder')
async def send_train_reminder(ctx):
    """إرسال تذكير التدريب يدوياً"""
    if not ctx.author.guild_permissions.administrator:
        await ctx.send("❌ تحتاج صلاحيات المدير لإرسال تذكير التدريب!")
        return
    
    # تحميل إعدادات التدريب
    try:
        if os.path.exists('train_reminder.json'):
            with open('train_reminder.json', 'r', encoding='utf-8') as f:
                train_settings = json.load(f)
        else:
            train_settings = {
                'message': "وقت التدريب! جميع أعضاء الكلان مطلوبين للحضور 🏋️",
                'channel_id': ctx.channel.id
            }
    except Exception as e:
        print(f"خطأ في تحميل إعدادات التدريب: {e}")
        train_settings = {
            'message': "وقت التدريب! جميع أعضاء الكلان مطلوبين للحضور 🏋️",
            'channel_id': ctx.channel.id
        }
    
    embed = discord.Embed(
        title="🏋️ تذكير التدريب",
        description=train_settings['message'],
        color=0x00ff00
    )
    embed.add_field(name="📅 التاريخ", value=datetime.now().strftime('%Y-%m-%d'), inline=True)
    embed.add_field(name="⏰ الوقت", value=datetime.now().strftime('%H:%M'), inline=True)
    embed.add_field(name="👤 تم الإرسال بواسطة", value=ctx.author.mention, inline=True)
    
    # نصائح تدريبية عشوائية
    training_tips = [
        "💡 تأكد من أن إعدادات الحساسية مناسبة لك",
        "🎯 ركز على دقة التصويب قبل السرعة",
        "🤝 التواصل مع الفريق مهم جداً",
        "📍 تعلم مواقع الخريطة جيداً",
        "⚡ لا تنس أخذ استراحات منتظمة",
        "🎮 تأكد من استقرار الإنترنت قبل التدريب"
    ]
    
    embed.add_field(
        name="💡 نصيحة اليوم",
        value=random.choice(training_tips),
        inline=False
    )
    
    embed.set_footer(text="FG CLAN Discord Bot • Training System")
    embed.set_thumbnail(url=ctx.guild.icon.url if ctx.guild.icon else None)
    
    await ctx.send(embed=embed)
    print(f"[TRAIN_REMINDER] تم إرسال تذكير التدريب بواسطة {ctx.author.display_name}")

@bot.command(name='findplayer')
async def find_player_by_id(ctx, player_id: str):
    """البحث عن لاعب بواسطة المعرف"""
    for user_id, card in player_cards.items():
        if card['player_id'].upper() == player_id.upper():
            member = ctx.guild.get_member(int(user_id))
            if member:
                embed = discord.Embed(
                    title="🔍 تم العثور على اللاعب!",
                    color=0x00ff00
                )
                embed.add_field(name="🆔 معرف اللاعب", value=f"`{card['player_id']}`", inline=True)
                embed.add_field(name="👤 الاسم", value=card['name'], inline=True)
                embed.add_field(name="🎮 ID اللعبة", value=card['game_id'], inline=True)
                embed.add_field(name="🎂 العمر", value=f"{card['age']} سنة", inline=True)
                embed.add_field(name="📱 الجهاز", value=card['device'], inline=True)
                embed.add_field(name="🖥️ الفريمات", value=f"{card['frames']} FPS", inline=True)
                embed.add_field(name="⚔️ المركز", value=card['team_role'], inline=True)
                embed.add_field(name="💬 Discord", value=member.mention, inline=True)
                embed.set_thumbnail(url=member.display_avatar.url)
                embed.set_footer(text="FG CLAN Discord Bot • Player Search")
                await ctx.send(embed=embed)
                return
    
    embed = discord.Embed(
        title="❌ لم يتم العثور على اللاعب",
        description=f"لم يتم العثور على لاعب بالمعرف `{player_id}`",
        color=0xff0000
    )
    await ctx.send(embed=embed)

@bot.command(name='playerslist')
async def list_all_players(ctx):
    """عرض قائمة جميع اللاعبين"""
    if not player_cards:
        embed = discord.Embed(
            title="📋 قائمة اللاعبين",
            description="لا توجد بطاقات لاعبين مسجلة حالياً",
            color=0xffaa00
        )
        await ctx.send(embed=embed)
        return
    
    embed = discord.Embed(
        title="📋 قائمة جميع اللاعبين",
        description=f"إجمالي اللاعبين المسجلين: **{len(player_cards)}**",
        color=0x00ff00
    )
    
    players_list = []
    for user_id, card in player_cards.items():
        member = ctx.guild.get_member(int(user_id))
        if member:
            players_list.append(f"🆔 `{card['player_id']}` - **{card['name']}** ({member.mention})")
        else:
            players_list.append(f"🆔 `{card['player_id']}` - **{card['name']}** (عضو غير موجود)")
    
    # تقسيم القائمة إلى مجموعات لتجنب تجاوز حد الأحرف
    for i in range(0, len(players_list), 10):
        chunk = players_list[i:i+10]
        embed.add_field(
            name=f"👥 اللاعبون {i+1}-{min(i+10, len(players_list))}",
            value="\n".join(chunk),
            inline=False
        )
    
    embed.set_footer(text="FG CLAN Discord Bot • Players List")
    await ctx.send(embed=embed)

# تم حذف الأمر المكرر - موجود في الأوامر العامة الاحترافية

# ==================== نظام الأغاني المحسن ====================

# إعدادات Spotify
try:
    # إعدادات Spotify (يمكن إضافتها لاحقاً)
    SPOTIFY_CLIENT_ID = "your_spotify_client_id"
    SPOTIFY_CLIENT_SECRET = "your_spotify_client_secret"
    
    # تفعيل Spotify إذا توفرت المفاتيح
    if SPOTIFY_CLIENT_ID != "your_spotify_client_id":
        spotify = spotipy.Spotify(client_credentials_manager=SpotifyClientCredentials(
            client_id=SPOTIFY_CLIENT_ID,
            client_secret=SPOTIFY_CLIENT_SECRET
        ))
        SPOTIFY_ENABLED = True
    else:
        SPOTIFY_ENABLED = False
        spotify = None
except:
    SPOTIFY_ENABLED = False
    spotify = None

# إعدادات yt-dlp محسنة للاستقرار
ytdl_format_options = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
    'prefer_ffmpeg': True,
    'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
    'restrictfilenames': True,
    'extract_flat': False,
    'age_limit': None,
    'geo_bypass': True,
}

# إعدادات ffmpeg محسنة مع مسار صحيح
ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -loglevel panic',
    'options': '-vn -bufsize 512k'
}

# تحديد مسار ffmpeg
ffmpeg_executable = os.path.join(os.getcwd(), 'ffmpeg.exe')
if os.path.exists(ffmpeg_executable):
    discord.FFmpegPCMAudio.executable = ffmpeg_executable
    print(f"[INFO] تم العثور على ffmpeg في: {ffmpeg_executable}")
else:
    print(f"[WARNING] لم يتم العثور على ffmpeg في: {ffmpeg_executable}")

# استخدام yt-dlp مع إعدادات محسنة
ytdl = youtube_dl.YoutubeDL(ytdl_format_options)

# دوال مساعدة للبحث في Spotify
async def search_spotify_track(query):
    """البحث عن أغنية في Spotify وإرجاع معلوماتها"""
    if not SPOTIFY_ENABLED or not spotify:
        return None
    
    try:
        # البحث في Spotify
        results = spotify.search(q=query, type='track', limit=1)
        if results['tracks']['items']:
            track = results['tracks']['items'][0]
            return {
                'name': track['name'],
                'artist': track['artists'][0]['name'],
                'duration': track['duration_ms'] // 1000,
                'url': track['external_urls']['spotify'],
                'search_query': f"{track['name']} {track['artists'][0]['name']}"
            }
    except Exception as e:
        print(f"[ERROR] خطأ في البحث في Spotify: {e}")
    
    return None

async def get_spotify_from_url(spotify_url):
    """استخراج معلومات الأغنية من رابط Spotify"""
    if not SPOTIFY_ENABLED or not spotify:
        return None
    
    try:
        # استخراج معرف الأغنية من الرابط
        if 'track/' in spotify_url:
            track_id = spotify_url.split('track/')[-1].split('?')[0]
            track = spotify.track(track_id)
            return {
                'name': track['name'],
                'artist': track['artists'][0]['name'],
                'duration': track['duration_ms'] // 1000,
                'url': track['external_urls']['spotify'],
                'search_query': f"{track['name']} {track['artists'][0]['name']}"
            }
    except Exception as e:
        print(f"[ERROR] خطأ في استخراج معلومات Spotify: {e}")
    
    return None

class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('url')
        self.duration = data.get('duration')

    @classmethod
    async def from_url(cls, url, *, loop=None, stream=True):
        loop = loop or asyncio.get_event_loop()
        
        try:
            print(f"[DEBUG] بدء استخراج البيانات من: {url}")
            
            # استخراج المعلومات من yt-dlp
            data = await loop.run_in_executor(None, lambda: ytdl.extract_info(url, download=not stream))
            
            if data is None:
                raise Exception("لم يتم العثور على الأغنية")
            
            print(f"[DEBUG] تم استخراج البيانات بنجاح")
            
            # التعامل مع نتائج البحث المتعددة
            if 'entries' in data:
                if not data['entries']:
                    raise Exception("لم يتم العثور على نتائج للبحث")
                data = data['entries'][0]
                print(f"[DEBUG] تم اختيار النتيجة الأولى من البحث")

            # الحصول على رابط التشغيل
            if stream:
                if 'url' in data:
                    filename = data['url']
                    print(f"[DEBUG] تم العثور على URL مباشر")
                else:
                    raise Exception("لا يمكن العثور على رابط التشغيل")
            else:
                filename = ytdl.prepare_filename(data)
            
            print(f"[DEBUG] العنوان: {data.get('title', 'غير معروف')}")
            
            # إنشاء مصدر الصوت مع معالجة أفضل للأخطاء
            try:
                ffmpeg_source = discord.FFmpegPCMAudio(filename, **ffmpeg_options, executable=ffmpeg_executable if os.path.exists(ffmpeg_executable) else 'ffmpeg')
                return cls(ffmpeg_source, data=data)
            except Exception as ffmpeg_error:
                print(f"[ERROR] خطأ في إنشاء مصدر الصوت: {ffmpeg_error}")
                raise Exception(f"فشل في إنشاء مصدر الصوت: {str(ffmpeg_error)}")
            
        except Exception as e:
            print(f"[ERROR] خطأ في YTDLSource.from_url: {e}")
            raise Exception(f"فشل في تحميل الأغنية: {str(e)}")

# تم حذف الأوامر المكررة - الأوامر الأصلية موجودة في مكان آخر في الكود

@bot.command(name='pl')
async def play_music(ctx, *, search):
    """تشغيل الأغاني من YouTube أو Spotify"""
    print(f"[DEBUG] تم استدعاء أمر pl بواسطة {ctx.author} للبحث عن: {search}")
    
    # التحقق من وجود المستخدم في قناة صوتية
    if not ctx.author.voice:
        embed = discord.Embed(
            title="❌ خطأ",
            description="يجب أن تكون في قناة صوتية لتشغيل الأغاني!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    voice_channel = ctx.author.voice.channel
    
    # التعامل مع الاتصال الصوتي بذكاء
    try:
        if ctx.voice_client:
            # إذا كان البوت متصل بقناة مختلفة، انتقل للقناة الجديدة
            if ctx.voice_client.channel != voice_channel:
                await ctx.voice_client.move_to(voice_channel)
                print(f"[DEBUG] تم الانتقال إلى القناة الصوتية: {voice_channel.name}")
            else:
                print(f"[DEBUG] البوت متصل بالفعل بالقناة الصحيحة: {voice_channel.name}")
        else:
            # إذا لم يكن البوت متصل، اتصل بالقناة
            await voice_channel.connect()
            print(f"[DEBUG] تم الاتصال بالقناة الصوتية: {voice_channel.name}")
    except Exception as e:
        embed = discord.Embed(
            title="❌ خطأ في الاتصال الصوتي",
            description=f"لا يمكن الاتصال بالقناة الصوتية.\nالخطأ: {str(e)}",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    # إيقاف أي أغنية تعمل حالياً
    if ctx.voice_client.is_playing():
        ctx.voice_client.stop()
    
    try:
        # رسالة التحميل
        embed_loading = discord.Embed(
            title="🔍 جاري البحث...",
            description=f"البحث عن: **{search}**",
            color=0x1DB954
        )
        loading_msg = await ctx.send(embed=embed_loading)
        
        spotify_info = None
        final_search_query = search
        
        # التحقق من وجود رابط Spotify
        if 'spotify.com' in search:
            print(f"[DEBUG] تم اكتشاف رابط Spotify")
            spotify_info = await get_spotify_from_url(search)
            if spotify_info:
                final_search_query = spotify_info['search_query']
                print(f"[DEBUG] تم استخراج معلومات Spotify: {spotify_info['name']} - {spotify_info['artist']}")
        
        # إذا لم يكن رابط Spotify، جرب البحث في Spotify أولاً
        elif SPOTIFY_ENABLED:
            print(f"[DEBUG] البحث في Spotify...")
            spotify_info = await search_spotify_track(search)
            if spotify_info:
                final_search_query = spotify_info['search_query']
                print(f"[DEBUG] تم العثور على الأغنية في Spotify: {spotify_info['name']} - {spotify_info['artist']}")
        
        # البحث في YouTube
        search_query = f"ytsearch1:{final_search_query}"
        print(f"[DEBUG] البحث في YouTube: {search_query}")
        
        # تحديث رسالة التحميل
        embed_loading.description = f"🎵 جاري تحميل الأغنية..."
        await loading_msg.edit(embed=embed_loading)
        
        player = await YTDLSource.from_url(search_query, loop=bot.loop, stream=True)
        print(f"[DEBUG] تم إنشاء player بنجاح: {player.title}")
        
        # تشغيل الأغنية مع معالجة محسنة للأخطاء
        def after_playing(error):
            if error:
                print(f'[ERROR] خطأ في التشغيل: {error}')
                # إرسال رسالة خطأ للمستخدم
                asyncio.create_task(ctx.send(embed=discord.Embed(
                    title="❌ خطأ في التشغيل",
                    description=f"حدث خطأ أثناء تشغيل الأغنية: {str(error)}",
                    color=0xff0000
                )))
            else:
                print(f'[INFO] انتهى تشغيل الأغنية: {player.title}')
        
        # التأكد من أن البوت متصل قبل التشغيل
        if not ctx.voice_client:
            raise Exception("البوت غير متصل بقناة صوتية")
            
        ctx.voice_client.play(player, after=after_playing)
        print(f"[INFO] بدء تشغيل الأغنية: {player.title}")
        
        # إنشاء رسالة النجاح
        embed_success = discord.Embed(
            title="🎵 يتم التشغيل الآن",
            color=0x1DB954
        )
        
        # استخدام معلومات Spotify إذا توفرت
        if spotify_info:
            embed_success.description = f"**{spotify_info['name']}**\n👤 {spotify_info['artist']}"
            embed_success.add_field(name="🎧 المصدر", value="Spotify → YouTube", inline=True)
            if spotify_info['duration']:
                duration_str = f"{spotify_info['duration'] // 60}:{spotify_info['duration'] % 60:02d}"
                embed_success.add_field(name="⏱️ المدة", value=duration_str, inline=True)
        else:
            embed_success.description = f"**{player.title}**"
            embed_success.add_field(name="🎧 المصدر", value="YouTube", inline=True)
            if hasattr(player, 'duration') and player.duration:
                duration_str = f"{player.duration // 60}:{player.duration % 60:02d}"
                embed_success.add_field(name="⏱️ المدة", value=duration_str, inline=True)
        
        embed_success.set_footer(text=f"طلب بواسطة {ctx.author.display_name}")
        
        await loading_msg.edit(embed=embed_success)
        print(f"[DEBUG] تم تشغيل الأغنية بنجاح: {player.title}")
        
    except Exception as e:
        print(f"[ERROR] خطأ في تشغيل الأغنية: {e}")
        embed_error = discord.Embed(
            title="❌ فشل في تشغيل الأغنية",
            description=f"حدث خطأ أثناء محاولة تشغيل الأغنية.\n\n**الخطأ:** ```{str(e)}```\n\n**الحلول المقترحة:**\n• تأكد من أن ffmpeg مثبت ويعمل\n• جرب أغنية أخرى\n• تأكد من اتصال الإنترنت",
            color=0xff0000
        )
        embed_error.set_footer(text="إذا استمرت المشكلة، تواصل مع المطور")
        try:
            await loading_msg.edit(embed=embed_error)
        except:
            await ctx.send(embed=embed_error)

@bot.command(name='stop')
async def stop_music(ctx):
    """إيقاف تشغيل الأغنية"""
    if ctx.voice_client:
        ctx.voice_client.stop()
        await ctx.voice_client.disconnect()
        embed = discord.Embed(
            title="⏹️ تم إيقاف التشغيل",
            description="تم إيقاف الأغنية وقطع الاتصال",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='pause')
async def pause_music(ctx):
    """إيقاف مؤقت للأغنية"""
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()
        embed = discord.Embed(
            title="⏸️ تم الإيقاف المؤقت",
            description="تم إيقاف الأغنية مؤقتاً",
            color=0xffaa00
        )
        await ctx.send(embed=embed)

@bot.command(name='resume')
async def resume_music(ctx):
    """استكمال تشغيل الأغنية"""
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()
        embed = discord.Embed(
            title="▶️ تم استكمال التشغيل",
            description="تم استكمال تشغيل الأغنية",
            color=0x1DB954
        )
        await ctx.send(embed=embed)
    else:
        embed = discord.Embed(
            title="❌ خطأ",
            description="لا توجد أغنية متوقفة مؤقتاً",
            color=0xff0000
        )
        await ctx.send(embed=embed)

@bot.command(name='spotify_setup')
async def spotify_setup(ctx, client_id=None, client_secret=None):
    """إعداد Spotify API (للمطورين فقط)"""
    global spotify, SPOTIFY_ENABLED, SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET
    
    if not ctx.author.guild_permissions.administrator:
        embed = discord.Embed(
            title="❌ غير مسموح",
            description="هذا الأمر للمطورين فقط",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not client_id or not client_secret:
        embed = discord.Embed(
            title="🎵 إعداد Spotify",
            description="**لتفعيل دعم Spotify:**\n\n1. اذهب إلى [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)\n2. أنشئ تطبيق جديد\n3. احصل على Client ID و Client Secret\n4. استخدم الأمر:\n```!spotify_setup [CLIENT_ID] [CLIENT_SECRET]```",
            color=0x1DB954
        )
        embed.add_field(
            name="📊 الحالة الحالية", 
            value="🔴 Spotify غير مفعل" if not SPOTIFY_ENABLED else "🟢 Spotify مفعل", 
            inline=False
        )
        await ctx.send(embed=embed)
        return
    
    # محاولة تفعيل Spotify
    try:
        SPOTIFY_CLIENT_ID = client_id
        SPOTIFY_CLIENT_SECRET = client_secret
        
        spotify = spotipy.Spotify(client_credentials_manager=SpotifyClientCredentials(
            client_id=SPOTIFY_CLIENT_ID,
            client_secret=SPOTIFY_CLIENT_SECRET
        ))
        
        # اختبار الاتصال
        test_search = spotify.search(q="test", type='track', limit=1)
        SPOTIFY_ENABLED = True
        
        embed = discord.Embed(
            title="✅ تم تفعيل Spotify بنجاح!",
            description="الآن يمكن للبوت البحث في Spotify وتشغيل الأغاني من روابط Spotify",
            color=0x1DB954
        )
        embed.add_field(name="🎵 الميزات الجديدة", value="• البحث في Spotify تلقائياً\n• دعم روابط Spotify\n• معلومات أفضل للأغاني", inline=False)
        await ctx.send(embed=embed)
        
    except Exception as e:
        embed = discord.Embed(
            title="❌ فشل في تفعيل Spotify",
            description=f"تأكد من صحة المفاتيح:\n```{str(e)}```",
            color=0xff0000
        )
        await ctx.send(embed=embed)

# قائمة قنوات الخط التلقائي
@bot.command(name='قنوات')
async def list_auto_channels(ctx):
    """عرض قائمة قنوات الخط التلقائي"""
    if not auto_channels:
        embed = discord.Embed(
            title="📋 قنوات الخط التلقائي",
            description="لا توجد قنوات محددة للخط التلقائي\nاستخدم `!خط` لاختيار القنوات",
            color=0xffaa00
        )
        await ctx.send(embed=embed)
        return
    
    embed = discord.Embed(
        title="📋 قنوات الخط التلقائي",
        description=f"عدد القنوات المفعلة: **{len(auto_channels)}**",
        color=0x00ff00
    )
    
    channels_list = []
    for channel_id in auto_channels:
        channel = ctx.guild.get_channel(channel_id)
        if channel:
            channels_list.append(f"📍 {channel.mention}")
        else:
            channels_list.append(f"❌ قناة محذوفة (ID: {channel_id})")
    
    embed.add_field(
        name="📍 القنوات المفعلة",
        value="\n".join(channels_list),
        inline=False
    )
    
    embed.add_field(
        name="💡 الأوامر المتاحة",
        value="`!خط` أو `!خط قنوات` - إعادة اختيار القنوات\n`!خط تلقائي <رسالتك>` - إرسال رسالة\n`!قنوات` - عرض القنوات الحالية",
        inline=False
    )
    
    embed.set_footer(text="FG CLAN Discord Bot • Auto Line System")
    await ctx.send(embed=embed)



# أحداث البوت
@bot.event
async def on_ready():
    print(f'[SUCCESS] البوت {bot.user} متصل بنجاح!')
    print(f'[INFO] متصل بـ {len(bot.guilds)} سيرفر')
    print(f'[INFO] معرف البوت: {bot.user.id}')
    print(f'[INFO] بادئة الأوامر: {BOT_SETTINGS.get("COMMAND_PREFIX", "!")}')
    
    # تحميل البيانات عند بدء التشغيل
    load_player_cards()
    load_warnings()
    load_teams()
    auto_channels = load_auto_channels()

# ==================== مهمة التذكير التدريبي التلقائية ====================

@tasks.loop(hours=48)  # كل 48 ساعة (يومين)
async def training_reminder_task():
    """إرسال تذكير التدريب كل يومين"""
    try:
        # معرف رول الكلان ومعرف قناة التذكير من config.py
        clan_role_id = ROLES.get('CLAN_ROLE', 1203378742202732625)
        reminder_channel_id = CHANNELS.get('TRAINING_REMINDER', 1203378742202732625)
        
        # البحث عن القناة
        channel = bot.get_channel(reminder_channel_id)
        if not channel:
            print(f"[ERROR] لم يتم العثور على قناة التذكير: {reminder_channel_id}")
            return
        
        # البحث عن الرول
        guild = channel.guild
        clan_role = guild.get_role(clan_role_id)
        if not clan_role:
            print(f"[ERROR] لم يتم العثور على رول الكلان: {clan_role_id}")
            return
        
        # إنشاء رسالة التذكير
        embed = discord.Embed(
            title="🏋️ تذكير التدريب الأسبوعي",
            description=f"**{clan_role.mention}**\n\n"
                       f"🔥 **تذكير مهم للجميع!** 🔥\n\n"
                       f"📅 **موعد التدريب:** يوم الجمعة الساعة 11:00 مساءً\n"
                       f"⏰ **لا تنسوا الحضور في الوقت المحدد**\n"
                       f"🎯 **الهدف:** تحسين التنسيق والمهارات الجماعية\n\n"
                       f"💪 **كونوا مستعدين وجاهزين للتدريب!**",
            color=0xff6600
        )
        
        embed.add_field(
            name="📋 ملاحظات مهمة",
            value="• تأكدوا من وجود إنترنت مستقر\n"
                  "• جهزوا الأجهزة والسماعات\n"
                  "• كونوا في القناة الصوتية قبل الموعد بـ 10 دقائق",
            inline=False
        )
        
        embed.set_footer(text="FG CLAN • Training Reminder System")
        embed.set_thumbnail(url="https://cdn.discordapp.com/attachments/1203378742202732625/1203378742202732625/training.png")
        
        # إرسال الرسالة
        await channel.send(embed=embed)
        print(f"[INFO] تم إرسال تذكير التدريب بنجاح في القناة: {channel.name}")
        
    except Exception as e:
        print(f"[ERROR] خطأ في إرسال تذكير التدريب: {e}")

@training_reminder_task.before_loop
async def before_training_reminder():
    """انتظار حتى يصبح البوت جاهزاً"""
    await bot.wait_until_ready()
    print("[INFO] مهمة التذكير التدريبي جاهزة للبدء")

# ==================== أمر خط الكلان المحدث ====================

@bot.command(name='خط')
async def clan_line_command(ctx):
    """أمر خط الكلان - يعرض خط الكلان مباشرة فقط"""
    try:
        # عرض خط الكلان مباشرة فقط
        clan_line_text = """🔥 **FG CLAN LINE** 🔥

╔══════════════════════════════════════╗
║            🏆 FG CLAN 🏆              ║
║                                      ║
║  🎮 نحن نبحث عن أفضل اللاعبين       ║
║  ⚔️ انضم إلينا واثبت مهاراتك        ║
║  🏅 كن جزءاً من النخبة              ║
║                                      ║
║  📞 للتواصل: تذكرة في السيرفر        ║
║  🎯 المتطلبات: مهارة عالية + التزام   ║
║                                      ║
║         🔥 FIERY GHOST 🔥            ║
╚══════════════════════════════════════╝

💪 **#FG_CLAN** 💪"""
        
        embed = discord.Embed(
            title="🔥 خط FG CLAN",
            description=clan_line_text,
            color=0xff0000
        )
        embed.set_footer(text="FG CLAN • Official Line")
        await ctx.send(embed=embed)
        
    except Exception as e:
        print(f"[ERROR] خطأ في أمر خط: {e}")
        # إرسال رسالة بسيطة بدون أي components
        await ctx.send("🔥 **FG CLAN LINE** 🔥\n\n╔══════════════════════════════════════╗\n║            🏆 FG CLAN 🏆              ║\n║                                      ║\n║  🎮 نحن نبحث عن أفضل اللاعبين       ║\n║  ⚔️ انضم إلينا واثبت مهاراتك        ║\n║  🏅 كن جزءاً من النخبة              ║\n║                                      ║\n║  📞 للتواصل: تذكرة في السيرفر        ║\n║  🎯 المتطلبات: مهارة عالية + التزام   ║\n║                                      ║\n║         🔥 FIERY GHOST 🔥            ║\n╚══════════════════════════════════════╝\n\n💪 **#FG_CLAN** 💪")

@bot.command(name='teammenu')
async def create_team_menu_command(ctx, channel: discord.TextChannel = None):
    
    embed = discord.Embed(
        title="🎮 **مركز إدارة الفرق**",
        description="```مرحباً بك في مركز إدارة الفرق! اختر ما تريد القيام به من الأزرار أدناه 🚀```",
        color=0x0099ff
    )
    
    embed.add_field(
        name="📋 **الخيارات المتاحة:**",
        value="""🔹 **إنشاء فريق** - إنشاء فريق جديد
🔹 **انضمام لفريق** - الانضمام لفريق موجود
🔹 **معلومات فريق** - عرض معلومات الفرق
🔹 **قائمة الفرق** - عرض جميع الفرق""",
        inline=False
    )
    
    embed.set_footer(text="FG CLAN - نظام إدارة الفرق")
    embed.timestamp = ctx.message.created_at
    
    try:
        view = TeamMenuView()
        await target_channel.send(embed=embed, view=view)
        await ctx.send(f"✅ تم إنشاء قائمة الفرق في {target_channel.mention}")
    except Exception as e:
        await ctx.send(f"❌ حدث خطأ في إنشاء قائمة الفرق: {e}")
        print(f"[ERROR] خطأ في إنشاء قائمة الفرق: {e}")

# ==================== إضافة slash command للـ teammenu ====================

@bot.tree.command(name="teammenu", description="إنشاء قائمة الفرق التفاعلية")
async def teammenu_slash(interaction: discord.Interaction, channel: discord.TextChannel = None):
    """Slash command لإنشاء قائمة الفرق التفاعلية"""
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ تحتاج صلاحيات المدير لإنشاء قائمة الفرق!", ephemeral=True)
        return
    
    target_channel = channel or interaction.channel
    
    embed = discord.Embed(
        title="🎮 **مركز إدارة الفرق**",
        description="```مرحباً بك في مركز إدارة الفرق! اختر ما تريد القيام به من الأزرار أدناه 🚀```",
        color=0x0099ff
    )
    
    embed.add_field(
        name="📋 **الخيارات المتاحة:**",
        value="""🔹 **إنشاء فريق** - إنشاء فريق جديد
🔹 **انضمام لفريق** - الانضمام لفريق موجود
🔹 **معلومات فريق** - عرض معلومات الفرق
🔹 **قائمة الفرق** - عرض جميع الفرق""",
        inline=False
    )
    
    embed.set_footer(text="FG CLAN - نظام إدارة الفرق")
    embed.timestamp = interaction.created_at
    
    try:
        view = TeamMenuView()
        await target_channel.send(embed=embed, view=view)
        await interaction.response.send_message(f"✅ تم إنشاء قائمة الفرق في {target_channel.mention}", ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f"❌ حدث خطأ في إنشاء قائمة الفرق: {e}", ephemeral=True)
        print(f"[ERROR] خطأ في إنشاء قائمة الفرق: {e}")

# ==================== أوامر الخط التلقائي ====================

@bot.command(name='خط_تلقائي', aliases=['autoline'])
async def send_auto_line(ctx, *, message):
    """إرسال رسالة للخط التلقائي"""
    if not ctx.author.guild_permissions.manage_messages:
        await ctx.send("❌ ليس لديك صلاحيات كافية لاستخدام هذا الأمر!")
        return
    
    if not auto_channels:
        await ctx.send("❌ لم يتم إعداد قنوات الخط التلقائي! استخدم `!خط قنوات` أولاً.")
        return
    
    sent_count = 0
    failed_count = 0
    
    for channel_id in auto_channels:
        try:
            channel = bot.get_channel(channel_id)
            if channel and channel.guild.id == ctx.guild.id:
                await channel.send(message)
                sent_count += 1
                await asyncio.sleep(0.5)  # تأخير بسيط لتجنب rate limit
        except Exception as e:
            failed_count += 1
            print(f"[ERROR] فشل إرسال الخط التلقائي للقناة {channel_id}: {e}")
    
    embed = discord.Embed(
        title="📢 تم إرسال الخط التلقائي",
        description=f"✅ تم الإرسال لـ **{sent_count}** قناة\n❌ فشل في **{failed_count}** قناة",
        color=0x00ff00 if failed_count == 0 else 0xff9900
    )
    embed.set_footer(text="FG CLAN Bot | الخط التلقائي")
    
    await ctx.send(embed=embed)

# ==================== نظام التذكير التلقائي للتدريب ====================

import json
from datetime import datetime, timedelta

# متغيرات التذكير
CLAN_ROLE_ID = 1203378742202732625  # رول الكلان
TRAINING_REMINDER_CHANNEL_ID = 1203378742202732625  # قناة التذكير
last_reminder_file = "last_reminder.json"

def load_last_reminder_date():
    """تحميل تاريخ آخر تذكير"""
    try:
        if os.path.exists(last_reminder_file):
            with open(last_reminder_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return datetime.fromisoformat(data.get('last_reminder', '2000-01-01'))
        return datetime(2000, 1, 1)
    except:
        return datetime(2000, 1, 1)

def save_last_reminder_date(date):
    """حفظ تاريخ آخر تذكير"""
    try:
        with open(last_reminder_file, 'w', encoding='utf-8') as f:
            json.dump({'last_reminder': date.isoformat()}, f)
    except Exception as e:
        print(f"[ERROR] خطأ في حفظ تاريخ التذكير: {e}")

async def send_training_reminder():
    """إرسال تذكير التدريب"""
    try:
        # البحث عن قناة التذكير
        channel = bot.get_channel(TRAINING_REMINDER_CHANNEL_ID)
        if not channel:
            print("[ERROR] لم يتم العثور على قناة التذكير")
            return
        
        # البحث عن رول الكلان
        guild = channel.guild
        clan_role = guild.get_role(CLAN_ROLE_ID)
        if not clan_role:
            print("[ERROR] لم يتم العثور على رول الكلان")
            return
        
        # إنشاء رسالة التذكير
        embed = discord.Embed(
            title="🏋️ تذكير تدريب FG CLAN",
            description=f"**تذكير لجميع أعضاء {clan_role.mention}**\n\n"
                       "🗓️ **موعد التدريب:**\n"
                       "📅 يوم الجمعة\n"
                       "🕐 الساعة 11:00\n\n"
                       "⚠️ **مطلوب الحضور:**\n"
                       "• جميع أعضاء الكلان\n"
                       "• إحضار الأسلحة والمعدات\n"
                       "• الالتزام بالمواعيد\n\n"
                       "💪 **استعدوا للتدريب الشاق!**",
            color=0xff6600
        )
        
        embed.add_field(
            name="📍 مكان التدريب",
            value="سيتم تحديد الغرفة قبل التدريب",
            inline=False
        )
        
        embed.set_footer(text="FG CLAN • نظام التذكير التلقائي")
        embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
        
        # إرسال التذكير
        await channel.send(f"{clan_role.mention}", embed=embed)
        
        # حفظ تاريخ آخر تذكير
        save_last_reminder_date(datetime.now())
        
        print(f"[TRAINING] تم إرسال تذكير التدريب بنجاح")
        
    except Exception as e:
        print(f"[ERROR] خطأ في إرسال تذكير التدريب: {e}")

# مهمة فحص التذكير كل ساعة
@bot.event
async def on_ready():
    print(f'[INFO] تم تسجيل دخول البوت: {bot.user}')
    print(f'[INFO] معرف البوت: {bot.user.id}')
    print(f'[INFO] بادئة الأوامر: {BOT_SETTINGS.get("COMMAND_PREFIX", "!")}')
    
    # تحميل البيانات عند بدء البوت
    load_player_cards()
    load_warnings()
    load_teams()
    load_auto_channels()
    
    # بدء مهمة فحص التذكير
    bot.loop.create_task(training_reminder_task())
    
    print(f"[DATA] تم تحميل {len(player_cards)} بطاقة لاعب")
    print(f"[DATA] تم تحميل {len(warnings)} تحذير")
    print("[TRAINING] تم بدء نظام التذكير التلقائي")

async def training_reminder_task():
    """مهمة فحص التذكير كل ساعة"""
    await bot.wait_until_ready()
    
    while not bot.is_closed():
        try:
            now = datetime.now()
            last_reminder = load_last_reminder_date()
            
            # فحص إذا مر يومين منذ آخر تذكير
            if (now - last_reminder).days >= 2:
                await send_training_reminder()
            
            # انتظار ساعة قبل الفحص التالي
            await asyncio.sleep(3600)  # 3600 ثانية = ساعة واحدة
            
        except Exception as e:
            print(f"[ERROR] خطأ في مهمة التذكير: {e}")
            await asyncio.sleep(3600)

# ==================== رسالة التهنئة عند إنشاء بطاقة الكلان ====================

async def send_clan_welcome_dm(member, player_id):
    """إرسال رسالة تهنئة خاصة عند إنشاء بطاقة الكلان"""
    try:
        embed = discord.Embed(
            title="🎉 مبروك! أهلاً بك في FG CLAN",
            description=f"**مرحباً {member.mention}!**\n\n"
                       "🔥 **تهانينا!** تم قبولك رسمياً في FG CLAN\n"
                       "👑 أنت الآن جزء من عائلة الكلان الكبيرة\n\n"
                       "📋 **معلومات مهمة:**",
            color=0x00ff00
        )
        
        embed.add_field(
            name="🆔 معرفك في الكلان",
            value=f"```{player_id}```\n⚠️ **احتفظ بهذا المعرف جيداً ولا تنساه!**\n"
                  "ستحتاجه في المباريات والفعاليات",
            inline=False
        )
        
        embed.add_field(
            name="📝 ملاحظات مهمة",
            value="• احفظ معرفك في مكان آمن\n"
                  "• التزم بقوانين الكلان\n"
                  "• شارك في التدريبات والمباريات\n"
                  "• تواصل مع الإدارة عند الحاجة",
            inline=False
        )
        
        embed.add_field(
            name="🏋️ التدريب",
            value="📅 **كل يوم جمعة الساعة 11:00**\n"
                  "سيتم تذكيرك تلقائياً كل يومين",
            inline=False
        )
        
        embed.set_footer(text="FG CLAN • مرحباً بك في العائلة!")
        embed.set_thumbnail(url=member.display_avatar.url)
        
        # إرسال الرسالة الخاصة
        await member.send(embed=embed)
        
        print(f"[CLAN] تم إرسال رسالة ترحيب خاصة للعضو: {member.display_name}")
        
    except Exception as e:
        print(f"[ERROR] فشل إرسال رسالة الترحيب الخاصة: {e}")
    print("\n[READY] البوت جاهز! استخدم !helpme لرؤية الأوامر")
    print("[DEBUG] الأوامر المتاحة: !helpme, !test, !خط, !قنوات")

# معالج ترحيب أعضاء الكلان الجدد
@bot.event
async def on_member_update(before, after):
    """يتم تشغيله عندما يحصل عضو على رول الكلان"""
    clan_role_id = ROLES.get('CLAN_ROLE', 1203378742202732625)  # ID رول الكلان
    welcome_channel_id = CHANNELS.get('WELCOME_CHANNEL', 1203387512895316019)  # ID قناة الترحيب
    
    # التحقق من إضافة رول الكلان
    if clan_role_id not in [role.id for role in before.roles] and clan_role_id in [role.id for role in after.roles]:
        welcome_channel = after.guild.get_channel(welcome_channel_id)
        if welcome_channel:
            embed = discord.Embed(
                title="🎉 مرحباً بعضو جديد في FG CLAN!",
                description=f"أهلاً وسهلاً {after.mention} في عائلة **FG CLAN**! 🔥",
                color=0x00ff00
            )
            embed.add_field(
                name="📝 خطوتك التالية",
                value="لا تنس إنشاء بطاقة اللاعب الخاصة بك باستخدام `!creatcard`",
                inline=False
            )
            embed.set_thumbnail(url=after.display_avatar.url)
            embed.set_footer(text="FG CLAN Discord Bot • Welcome System")
            
            try:
                await welcome_channel.send(embed=embed)
                print(f"[WELCOME] تم ترحيب العضو الجديد: {after.display_name}")
            except Exception as e:
                print(f"[ERROR] فشل في إرسال رسالة الترحيب: {e}")

# ==================== نظام تذاكر دخول الكلان ====================

# View لزر استلام التذكرة
class TicketClaimView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="استلام التكت", style=discord.ButtonStyle.green, emoji="✅")
    async def claim_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        # التحقق من رول تيكت سبورت
        ticket_support_role_id = 1301680089884393594
        ticket_support_role = discord.utils.get(interaction.user.roles, id=ticket_support_role_id)
        
        if not ticket_support_role:
            await interaction.response.send_message("❌ يجب أن تكون عضو في فريق تيكت سبورت لاستلام التذاكر!", ephemeral=True)
            return
        
        try:
            # تغيير اسم التذكرة باسم الشخص الذي ضغط على الزر
            new_channel_name = f"ticket-{interaction.user.display_name.lower().replace(' ', '-')}"
            await interaction.channel.edit(name=new_channel_name)
            
            # إرسال رسالة تأكيد استلام التذكرة
            embed = discord.Embed(
                title="✅ تم استلام التذكرة بنجاح!",
                description=f"تم استلام هذه التذكرة بواسطة {interaction.user.mention}",
                color=0x00ff00
            )
            embed.add_field(
                name="👮 مسؤول الدعم",
                value=interaction.user.mention,
                inline=True
            )
            embed.add_field(
                name="🕰️ وقت الاستلام",
                value=f"<t:{int(interaction.created_at.timestamp())}:F>",
                inline=True
            )
            embed.set_footer(text="FG CLAN • Ticket System")
            
            await interaction.response.send_message(embed=embed)
            print(f"[TICKET] تم استلام تذكرة بواسطة {interaction.user.display_name}")
            
        except Exception as e:
            await interaction.response.send_message(f"❌ حدث خطأ أثناء استلام التذكرة: {e}", ephemeral=True)
            print(f"[ERROR] خطأ في استلام التذكرة: {e}")

# Event handler لمراقبة إنشاء القنوات الجديدة (التذاكر)
@bot.event
async def on_guild_channel_create(channel):
    """يتم تشغيله عند إنشاء قناة جديدة (تذكرة)"""
    # التحقق من أن القناة هي تذكرة (تبدأ بـ ticket-) وفي كاتيجوري تكتات الكلان
    clan_tickets_category_id = 1203381659760599102  # كاتيجوري تكتات الكلان
    
    if (isinstance(channel, discord.TextChannel) and 
        channel.name.startswith('ticket-') and 
        (clan_tickets_category_id is None or channel.category_id == clan_tickets_category_id)):
        try:
            # انتظار قصير للتأكد من إنشاء القناة بالكامل
            await asyncio.sleep(2)
            
            # إرسال رسالة الترحيب مع الفورم
            welcome_message = """𝐖𝐞𝐥𝐜𝐨𝐦𝐞 𝐓𝐨 𝐎𝐮𝐫 𝐂𝐥𝐚𝐧

1- اسمك :

2- سنك :

3- نوع جهازك :

4- كام فريم :

5- مركزك في الاسكرمات :

6- كنت فكلانات اي :

7- معاك فديو :

املي الفورم وانتظر تستر يعملك تست بسيط يشوف بيه مستواك"""
            
            embed = discord.Embed(
                title="🎆 مرحباً بك في FG CLAN!",
                description=welcome_message,
                color=0x0099ff
            )
            embed.set_footer(text="FG CLAN • Ticket System")
            embed.set_thumbnail(url=channel.guild.icon.url if channel.guild.icon else None)
            
            # إرسال الرسالة مع زر استلام التذكرة
            view = TicketClaimView()
            await channel.send(embed=embed, view=view)
            
            print(f"[TICKET] تم إرسال رسالة الترحيب في تذكرة جديدة: {channel.name}")
            
        except Exception as e:
            print(f"[ERROR] خطأ في إرسال رسالة الترحيب للتذكرة: {e}")

# معالج الأخطاء
@bot.event
async def on_command_error(ctx, error):
    """معالج الأخطاء للأوامر"""
    if isinstance(error, commands.CommandNotFound):
        print(f"[DEBUG] أمر غير موجود: {ctx.message.content}")
        await ctx.send(f"❌ الأمر `{ctx.message.content}` غير موجود! استخدم `!helpme` لرؤية الأوامر المتاحة.")
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ ليس لديك صلاحيات كافية لاستخدام هذا الأمر!")
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ البوت لا يملك الصلاحيات المطلوبة!")
    else:
        print(f"[ERROR] خطأ في الأمر {ctx.command}: {error}")
        await ctx.send(f"❌ حدث خطأ أثناء تنفيذ الأمر: {error}")

# مزامنة slash commands عند بدء البوت
@bot.event
async def on_ready():
    print(f'[INFO] {bot.user} متصل بنجاح!')
    print(f'[INFO] البوت موجود في {len(bot.guilds)} خادم')
    
    # مزامنة slash commands
    try:
        synced = await bot.tree.sync()
        print(f'[INFO] تم مزامنة {len(synced)} slash command')
    except Exception as e:
        print(f'[ERROR] فشل في مزامنة slash commands: {e}')
    
    # بدء مهمة تذكير التدريب
    try:
        training_reminder_task.start()
        print("[INFO] تم تشغيل مهمة التذكير التدريبي بنجاح!")
    except Exception as e:
        print(f"[ERROR] فشل في تشغيل مهمة التذكير التدريبي: {e}")
    
    print("[INFO] تم تشغيل البوت بنجاح!")

# تشغيل البوت
if __name__ == "__main__":
    if BOT_TOKEN == "YOUR_ACTUAL_BOT_TOKEN_HERE":
        print("[ERROR] يجب تعديل BOT_TOKEN في ملف config.py أولاً!")
        print("[INFO] افتح ملف config.py وضع Token البوت الحقيقي مكان YOUR_ACTUAL_BOT_TOKEN_HERE")
        exit(1)
    
    try:
        print("[START] بدء تشغيل البوت...")
        print(f"[DEBUG] Token البوت: {BOT_TOKEN[:20]}...")
        bot.run(BOT_TOKEN)
    except Exception as e:
        print(f"[ERROR] خطأ في تشغيل البوت: {e}")
        if "Improper token" in str(e):
            print("[HELP] تأكد من أن Token البوت صحيح في ملف config.py")
        elif "Unauthorized" in str(e):
            print("[HELP] Token البوت غير صحيح أو منتهي الصلاحية")
        else:
            print(f"[ERROR] خطأ غير متوقع: {e}")
