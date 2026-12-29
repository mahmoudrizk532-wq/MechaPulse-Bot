import csv, os, random
from datetime import datetime
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

TOKEN = os.getenv("BOT_TOKEN", "PUT_NEW_TOKEN_HERE")
LOG_FILE = "sensor_log.csv"
state = {"power": False, "angle": 90, "temp": 28.0, "humidity": 45.0, "load": 20.0, "max_temp": 50.0}

def log_event(action: str) -> None:
    new_file = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["time", "action", "power", "angle", "temp", "humidity", "load"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), action, state["power"], state["angle"], state["temp"], state["humidity"], state["load"]])
def main_kb(): return InlineKeyboardMarkup([[InlineKeyboardButton("Control & Telemetry", callback_data="m_ctrl")], [InlineKeyboardButton("MechaCalc Tools", callback_data="m_calc")]])
def ctrl_kb():
    p = "ON" if state["power"] else "OFF"
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"Power: {p}", callback_data="c_pwr")], [InlineKeyboardButton("-15", callback_data="c_minus"), InlineKeyboardButton(f"{state['angle']} deg", callback_data="noop"), InlineKeyboardButton("+15", callback_data="c_plus")], [InlineKeyboardButton("Read Sensors", callback_data="c_read"), InlineKeyboardButton("Logs", callback_data="c_logs")], [InlineKeyboardButton("Main Menu", callback_data="m_main")]])
def calc_kb(): return InlineKeyboardMarkup([[InlineKeyboardButton("Ohm", callback_data="k_ohm"), InlineKeyboardButton("Torque", callback_data="k_torque"), InlineKeyboardButton("Gear", callback_data="k_gear")], [InlineKeyboardButton("Main Menu", callback_data="m_main")]])
async def safe_edit(q, text, kb=None):
    try: await q.edit_message_text(text, reply_markup=kb)
    except BadRequest as e:
        if "Message is not modified" not in str(e): raise
async def start_cmd(u: Update, c: ContextTypes.DEFAULT_TYPE): c.user_data.pop("mode", None); await u.message.reply_text("MechaPulse Bot ready.", reply_markup=main_kb())
async def on_button(u: Update, c: ContextTypes.DEFAULT_TYPE):
    q = u.callback_query; await q.answer(); d = q.data
    if d == "noop": return
    if d == "m_main": c.user_data.pop("mode", None); await safe_edit(q, "Main Menu:", main_kb())
    elif d == "m_ctrl": await safe_edit(q, "Control Panel:", ctrl_kb())
    elif d == "c_pwr": state["power"] = not state["power"]; log_event("pwr"); await safe_edit(q, f"Power: {'ON' if state['power'] else 'OFF'}", ctrl_kb())
    elif d == "c_plus": state["angle"] = min(180, state["angle"] + 15); log_event("plus"); await safe_edit(q, f"Angle: {state['angle']}", ctrl_kb())
    elif d == "c_minus": state["angle"] = max(0, state["angle"] - 15); log_event("minus"); await safe_edit(q, f"Angle: {state['angle']}", ctrl_kb())
    elif d == "c_read":
        state["temp"] = round(random.uniform(25.0, 58.0), 1); state["humidity"] = round(random.uniform(30.0, 75.0), 1); state["load"] = round(random.uniform(10.0, 95.0), 1); log_event("read")
        alert = "\nALERT: Over-temp auto-shutdown!" if state["temp"] > state["max_temp"] else ""
        if alert: state["power"] = False
        await safe_edit(q, f"Temp: {state['temp']} C\nHum: {state['humidity']}%\nLoad: {state['load']}%\nAngle: {state['angle']}{alert}", ctrl_kb())
    elif d == "c_logs":
        rows = list(csv.reader(open(LOG_FILE, encoding="utf-8")))[1:][-5:] if os.path.exists(LOG_FILE) else []
        await safe_edit(q, "\n".join(f"{r[0]} | {r[1]} | {r[4]}C" for r in rows) if rows else "No logs yet.", ctrl_kb())
    elif d == "m_calc": await safe_edit(q, "MechaCalc:", calc_kb())
    elif d == "k_ohm": c.user_data["mode"] = "ohm"; await safe_edit(q, "Send I and R (e.g. 2.5 10)")
    elif d == "k_torque": c.user_data["mode"] = "torque"; await safe_edit(q, "Send F and r (e.g. 50 0.2)")
    elif d == "k_gear": c.user_data["mode"] = "gear"; await safe_edit(q, "Send N1 and N2 (e.g. 12 36)")
async def on_text(u: Update, c: ContextTypes.DEFAULT_TYPE):
    m = c.user_data.get("mode")
    if not m: return
    try: a, b = map(float, u.message.text.strip().split())
    except Exception: await u.message.reply_text("Send two numbers, e.g. 10 2.5"); return
    if m == "ohm": out = f"V = {a * b:.2f} V"
    elif m == "torque": out = f"T = {a * b:.2f} N*m"
    else:
        if a == 0: await u.message.reply_text("N1 cannot be 0"); return
        out = f"Ratio = {b / a:.2f}:1"
    c.user_data.pop("mode", None); await u.message.reply_text(out, reply_markup=calc_kb())
def main():
    if not TOKEN or TOKEN == "PUT_NEW_TOKEN_HERE": raise RuntimeError("Set BOT_TOKEN")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd)); app.add_handler(CallbackQueryHandler(on_button)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print("MechaPulse Bot is running..."); app.run_polling(drop_pending_updates=True)
if __name__ == "__main__": main()
