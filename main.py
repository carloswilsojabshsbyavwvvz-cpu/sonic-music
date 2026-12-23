
import os
import asyncio
import discord
import yt_dlp

from discord.ext import commands
from discord import app_commands

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

queues = {}
titles = {}

ydl_options = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch1:"
}


def search_music(query):
    with yt_dlp.YoutubeDL(ydl_options) as ydl:
        info = ydl.extract_info(query, download=False)
        if "entries" in info:
            info = info["entries"][0]
        return info["webpage_url"], info["title"]


def get_audio(url):
    with yt_dlp.YoutubeDL(ydl_options) as ydl:
        return ydl.extract_info(url, download=False)


async def play_next(guild):
    voice = guild.voice_client
    if not voice or not queues.get(guild.id):
        return

    url, title = queues[guild.id].pop(0)

    try:
        info = await asyncio.to_thread(get_audio, url)
        source = discord.FFmpegPCMAudio(
            info["url"],
            before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
            options="-vn"
        )

        voice.play(
            source,
            after=lambda error: asyncio.run_coroutine_threadsafe(
                play_next(guild), bot.loop
            )
        )

        titles[guild.id] = title
        print("Tocando:", title)

    except Exception as error:
        print("Erro:", error)
        await play_next(guild)


@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"SONIC MUSIC conectado: {bot.user}")


@bot.tree.command(name="play", description="Pesquisar e tocar uma música")
@app_commands.describe(musica="Nome da música")
async def play(interaction: discord.Interaction, musica: str):
    await interaction.response.defer()

    if not interaction.user.voice:
        await interaction.followup.send(
            "Entre em um canal de voz primeiro!"
        )
        return

    channel = interaction.user.voice.channel
    voice = interaction.guild.voice_client

    if voice is None:
        voice = await channel.connect()
    elif voice.channel != channel:
        await voice.move_to(channel)

    try:
        url, title = await asyncio.to_thread(search_music, musica)

        queues.setdefault(interaction.guild.id, [])
        queues[interaction.guild.id].append((url, title))

        if not voice.is_playing() and not voice.is_paused():
            await play_next(interaction.guild)

            mensagem = f"🎵 Tocando agora: **{title}**"
        else:
            mensagem = f"📥 Adicionada à fila: **{title}**"

        await interaction.followup.send(mensagem)

    except Exception as error:
        print(error)
        await interaction.followup.send(
            "Não consegui encontrar essa música."
        )


@bot.tree.command(name="skip", description="Pular música")
async def skip(interaction: discord.Interaction):
    voice = interaction.guild.voice_client
    if voice and voice.is_playing():
        voice.stop()
        await interaction.response.send_message("⏭️ Música pulada!")
    else:
        await interaction.response.send_message("Não tem música tocando.")


@bot.tree.command(name="pause", description="Pausar música")
async def pause(interaction: discord.Interaction):
    voice = interaction.guild.voice_client
    if voice and voice.is_playing():
        voice.pause()
        await interaction.response.send_message("⏸️ Música pausada!")
    else:
        await interaction.response.send_message("Não tem música tocando.")


@bot.tree.command(name="resume", description="Continuar música")
async def resume(interaction: discord.Interaction):
    voice = interaction.guild.voice_client
    if voice and voice.is_paused():
        voice.resume()
        await interaction.response.send_message("▶️ Música continuando!")
    else:
        await interaction.response.send_message("A música não está pausada.")


@bot.tree.command(name="queue", description="Ver fila de músicas")
async def queue(interaction: discord.Interaction):
    fila = queues.get(interaction.guild.id, [])

    if not fila:
        await interaction.response.send_message("📭 A fila está vazia!")
        return

    texto = "\n".join(
        f"{i+1}. {item[1]}" for i, item in enumerate(fila)
    )

    atual = titles.get(interaction.guild.id, "Nenhuma")
    await interaction.response.send_message(
        f"🎵 **Tocando:** {atual}\n\n**📜 Próximas músicas:**\n{texto}"
    )


@bot.tree.command(name="stop", description="Parar e limpar a fila")
async def stop(interaction: discord.Interaction):
    voice = interaction.guild.voice_client

    queues[interaction.guild.id] = []
    titles.pop(interaction.guild.id, None)

    if voice:
        await voice.disconnect()

    await interaction.response.send_message("⏹️ SONIC MUSIC parado!")


token = os.getenv("DISCORD_TOKEN")

if not token:
    raise RuntimeError("DISCORD_TOKEN não configurado!")

bot.run(token)
