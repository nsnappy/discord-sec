import discord
import os
import requests
from discord.ext import commands
from discord.ui import Button, View
from flask import Flask, request
from threading import Thread

# --- CONFIGURATION (Set these in your Host's Environment Variables) ---
TOKEN = os.getenv('DISCORD_TOKEN')
CLIENT_ID = os.getenv('DISCORD_CLIENT_ID')
CLIENT_SECRET = os.getenv('DISCORD_CLIENT_SECRET')
REDIRECT_URI = os.getenv('REDIRECT_URI')
GUILD_ID = int(os.getenv('GUILD_ID', 0))
LOG_CHANNEL_ID = int(os.getenv('LOG_CHANNEL_ID', 0))
VERIFIED_ROLE_ID = int(os.getenv('VERIFIED_ROLE_ID', 0))

# --- WEB SERVER SETUP ---
app = Flask(__name__)

def get_tokens(code):
    data = {
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': REDIRECT_URI
    }
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    r = requests.post('https://discord.com/api/v10/oauth2/token', data=data, headers=headers)
    r.raise_for_status()
    return r.json()

def get_user_info(access_token):
    headers = {'Authorization': f'Bearer {access_token}'}
    r = requests.get('https://discord.com/api/v10/users/@me', headers=headers)
    r.raise_for_status()
    return r.json()

@app.route('/')
def home():
    return "Verification Bot is Online!"

@app.route('/callback')
def callback():
    code = request.args.get('code')
    if not code:
        return "Verification Failed: No code provided.", 400

    try:
        tokens = get_tokens(code)
        user_info = get_user_info(tokens['access_token'])

        user_ip = request.headers.get('X-Forwarded-For', request.remote_addr).split(',')[0]
        ip_res = requests.get(f"https://ip-api.com/json/{user_ip}?fields=status,continent,country,regionName,city,lat,isp,query").json()

        log_content = (
            f"**New Verification Log**\n"
            f"discord username - {user_info.get('username')}\n"
            f"discord id - {user_info.get('id')}\n"
            f"ip - {user_ip}\n"
            f"continent - {ip_res.get('continent', 'N/A')}\n"
            f"isp - {ip_res.get('isp', 'N/A')}\n"
            f"latitude - {ip_res.get('lat', 'N/A')}\n"
            f"region - {ip_res.get('regionName', 'N/A')}\n"
            f"country - {ip_res.get('country', 'N/A')}"
        )

        bot.loop.create_task(finalize_verification(user_info['id'], log_content))

        return "<h1>You have been verified and been given the verified role u can close this site</h1>"
    except Exception as e:
        print(f"Error during callback: {e}")
        return f"An error occurred: {e}", 500


def run_flask():
    app.run(host='0.0.0.0', port=8080)

# --- DISCORD BOT SETUP ---
intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

async def finalize_verification(user_id, log_text):
    channel = bot.get_channel(LOG_CHANNEL_ID)
    if channel:
        await channel.send(log_text)

    guild = bot.get_guild(GUILD_ID)
    if guild:
        member = guild.get_member(int(user_id))
        if member:
            role = guild.get_role(VERIFIED_ROLE_ID)
            if role:
                await member.add_roles(role)

class VerifyView(View):
    def __init__(self):
        super().__init__(timeout=None)
        auth_url = (
            f"https://discord.com/api/oauth2/authorize"
            f"?client_id={CLIENT_ID}"
            f"&redirect_uri={REDIRECT_URI.replace(':', '%3A').replace('/', '%2F')}"
            f"&response_type=code&scope=identify"
        )
        self.add_item(Button(label="Verify", url=auth_url, style=discord.ButtonStyle.link))

@bot.command()
@commands.has_permissions(administrator=True)
async def setup_verify(ctx):
    embed = discord.Embed(
        title="✅ Verification Required",
        description=(
            "Please verify to get access to the following channels.\n\n"
            "Click the button below to verify your Discord account and gain access.\n"
            "You will be redirected to Discord's secure login."
        ),
        color=discord.Color.green()
    )
    await ctx.send(embed=embed, view=VerifyView())

@bot.event
async def on_ready():
    print(f'Bot active as {bot.user}')  

# --- START ---
if __name__ == "__main__":
    t = Thread(target=run_flask)
    t.start()
    bot.run(TOKEN)