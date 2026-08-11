"""UI translation catalogue (ru string → {lang: translation}). LLM-generated.

Placeholders like {name} and HTML tags are preserved in every translation. Languages:
en, es, fr, de, zh (ru is the source).
"""

from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
 " · дубликатов пропущено {n}": {
  "en": " · duplicates skipped {n}",
  "es": " · se omitieron duplicados {n}",
  "fr": " · doublons ignorés {n}",
  "de": " · doppelte Einträge übersprungen {n}",
  "zh": " · 跳过重复项 {n}"
 },
 " Все ошибки исправлены 💪": {
  "en": " All mistakes fixed 💪",
  "es": " Todos los errores corregidos 💪",
  "fr": " Toutes les erreurs corrigées 💪",
  "de": " Alle Fehler behoben 💪",
  "zh": " 所有错误已修正💪"
 },
 " Прогресс сохранён, остальное вернётся в следующий план.": {
  "en": " Progress saved; the rest will return in the next plan.",
  "es": " Progreso guardado; lo demás volverá en el próximo plan.",
  "fr": " Progrès enregistré, le reste reviendra dans le prochain plan.",
  "de": " Fortschritt gespeichert, der Rest kommt im nächsten Plan zurück.",
  "zh": " 进度已保存，其余内容将在下个计划中返回。"
 },
 " → тема <b>{group}</b>.": {
  "en": " → topic <b>{group}</b>.",
  "es": " → tema <b>{group}</b>.",
  "fr": " → le thème <b>{group}</b>.",
  "de": " → Thema <b>{group}</b>.",
  "zh": " → 主题 <b>{group}</b>。"
 },
 ". Разбираю по темам…": {
  "en": ". I’m working through the topics…",
  "es": ". Estoy revisando los temas…",
  "fr": ". Je passe par thèmes…",
  "de": ". Ich gehe die Themen durch…",
  "zh": ". 我正在按主题整理……"
 },
 "30с": {
  "en": "30s",
  "es": "30s",
  "fr": "30s",
  "de": "30s",
  "zh": "30秒"
 },
 "60с": {
  "en": "60s",
  "es": "60s",
  "fr": "60s",
  "de": "60s",
  "zh": "60秒"
 },
 "90с": {
  "en": "90s",
  "es": "90s",
  "fr": "90s",
  "de": "90s",
  "zh": "90秒"
 },
 "<b>Вопросы</b> (ответ — под спойлером):": {
  "en": "<b>Questions</b> (answer — under the spoiler):",
  "es": "<b>Preguntas</b> (la respuesta — debajo del spoiler):",
  "fr": "<b>Questions</b> (la réponse — sous le spoiler) :",
  "de": "<b>Fragen</b> (die Antwort — unter dem Spoiler):",
  "zh": "<b>问题</b>（答案在剧透下方）："
 },
 "A1 · начальный": {
  "en": "A1 · beginner",
  "es": "A1 · principiante",
  "fr": "A1 · débutant",
  "de": "A1 · Anfänger",
  "zh": "A1 · 初级"
 },
 "A2 · элементарный": {
  "en": "A2 · elementary",
  "es": "A2 · elemental",
  "fr": "A2 · élémentaire",
  "de": "A2 · elementar",
  "zh": "A2 · 基础"
 },
 "B1 · средний": {
  "en": "B1 · intermediate",
  "es": "B1 · intermedio",
  "fr": "B1 · intermédiaire",
  "de": "B1 · mittelstufe",
  "zh": "B1 · 中级"
 },
 "B2 · выше среднего": {
  "en": "B2 · upper-intermediate",
  "es": "B2 · por encima de lo intermedio",
  "fr": "B2 · au-dessus de la moyenne",
  "de": "B2 · oberes Mittelmaß",
  "zh": "B2 · 中上"
 },
 "C1 · продвинутый": {
  "en": "C1 · advanced",
  "es": "C1 · avanzado",
  "fr": "C1 · avancé",
  "de": "C1 · fortgeschritten",
  "zh": "C1 · 进阶"
 },
 "C2 · свободный": {
  "en": "C2 · fluent",
  "es": "C2 · fluido",
  "fr": "C2 · libre",
  "de": "C2 · frei",
  "zh": "C2 · 自如"
 },
 "LLM недоступен — оцени сам, насколько вспомнил:": {
  "en": "LLM is unavailable — judge for yourself how much you remembered:",
  "es": "El LLM no está disponible: tú mismo evalúa cuánto te acordaste:",
  "fr": "Le LLM est indisponible — à toi de juger à quel point tu t’en es souvenu :",
  "de": "LLM nicht verfügbar — entscheide selbst, wie gut du dich erinnert hast:",
  "zh": "LLM 不可用——你自己判断你还记得多少："
 },
 "{emoji}<b>{term}</b> — {tr}": {
  "en": "{emoji}<b>{term}</b> — {tr}",
  "es": "{emoji}<b>{term}</b> — {tr}",
  "fr": "{emoji}<b>{term}</b> — {tr}",
  "de": "{emoji}<b>{term}</b> — {tr}",
  "zh": "{emoji}<b>{term}</b> — {tr}"
 },
 "{flag} На сегодня всё 🎉 План уже пройден. Можно потренироваться: /groups": {
  "en": "{flag} That’s everything for today 🎉 The plan is done. You can practice: /groups",
  "es": "{flag} ¡Eso es todo para hoy! 🎉 El plan ya se completó. Puedes practicar: /groups",
  "fr": "{flag} C’est tout pour aujourd’hui 🎉 Le programme est terminé. Vous pouvez vous entraîner : /groups",
  "de": "{flag} Das ist alles für heute 🎉 Der Plan ist schon durch. Du kannst üben: /groups",
  "zh": "{flag} 今天就到这里了 🎉 计划已经完成。你可以练习：/groups"
 },
 "{flag} На сегодня план выполнен 🎉 Можно потренировать группу: /groups или сменить профиль: /lang": {
  "en": "{flag} Today’s plan is completed 🎉 You can practice the group: /groups or change your profile: /lang",
  "es": "{flag} El plan de hoy está completado 🎉 Puedes practicar el grupo: /groups o cambiar el perfil: /lang",
  "fr": "{flag} Le programme d’aujourd’hui est terminé 🎉 Vous pouvez vous entraîner sur le groupe : /groups ou changer de profil : /lang",
  "de": "{flag} Der heutige Plan ist abgeschlossen 🎉 Du kannst die Gruppe üben: /groups oder dein Profil wechseln: /lang",
  "zh": "{flag} 今日计划已完成 🎉 你可以练习该组：/groups 或更换个人资料：/lang"
 },
 "{n} новых × {k} техник": {
  "en": "{n} new × {k} techniques",
  "es": "{n} nuevas × {k} técnicas",
  "fr": "{n} nouvelles × {k} techniques",
  "de": "{n} neue × {k} Techniken",
  "zh": "{n} 个新 × {k} 种技巧"
 },
 "{n} повторений": {
  "en": "{n} repetitions",
  "es": "{n} repeticiones",
  "fr": "{n} répétitions",
  "de": "{n} Wiederholungen",
  "zh": "{n} 次重复"
 },
 "Авто-показ ответа по молчанию: <b>{v} сек</b>.": {
  "en": "Auto-show answer by default: <b>{v} sec</b>.",
  "es": "Mostrar automáticamente la respuesta por defecto: <b>{v} s</b>.",
  "fr": "Affichage automatique de la réponse par défaut : <b>{v} s</b>.",
  "de": "Antwort standardmäßig automatisch anzeigen: <b>{v} Sek.</b>.",
  "zh": "默认自动显示答案：<b>{v} 秒</b>。"
 },
 "Авто-показ ответа по молчанию: <b>выключен</b>.": {
  "en": "Auto-show answer is turned off: <b>off</b>.",
  "es": "Mostrar automático de la respuesta desactivado: <b>desactivado</b>.",
  "fr": "Affichage automatique de la réponse désactivé : <b>désactivé</b>.",
  "de": "Antwort-Autoanzeige ist ausgeschaltet: <b>ausgeschaltet</b>.",
  "zh": "默认自动显示答案：<b>已关闭</b>。"
 },
 "Авто-показ по молчанию: <b>адаптивно</b> (8–20с по твоей скорости).": {
  "en": "Auto-show by silence: <b>adaptive</b> (8–20s based on your speed).",
  "es": "Mostrar automático por silencio: <b>adaptativo</b> (8–20 s según tu velocidad).",
  "fr": "Affichage auto en cas de silence : <b>adaptatif</b> (8–20 s selon ta vitesse).",
  "de": "Auto-Anzeige bei Stille: <b>adaptiv</b> (8–20 Sek. je nach deiner Geschwindigkeit).",
  "zh": "静默后自动显示：<b>自适应</b>（根据你的速度：8–20 秒）。"
 },
 "Активной сессии нет. Начать: /review или /groups": {
  "en": "No active session. Start: /review or /groups",
  "es": "No hay una sesión activa. Inicia: /review o /groups",
  "fr": "Aucune session active. Démarrer : /review ou /groups",
  "de": "Keine aktive Sitzung. Starten: /review oder /groups",
  "zh": "当前没有活跃会话。开始：/review 或 /groups"
 },
 "Активный профиль — с ним работают /review, /groups, /words, /mode, /level:": {
  "en": "Active profile — it is used for /review, /groups, /words, /mode, /level:",
  "es": "Perfil activo: se usa para /review, /groups, /words, /mode, /level:",
  "fr": "Profil actif — utilisé pour /review, /groups, /words, /mode, /level :",
  "de": "Aktives Profil — wird für /review, /groups, /words, /mode, /level verwendet:",
  "zh": "当前资料：用于 /review、/groups、/words、/mode、/level："
 },
 "В этой группе нет слов.": {
  "en": "There are no words in this group.",
  "es": "No hay palabras en este grupo.",
  "fr": "Il n’y a pas de mots dans ce groupe.",
  "de": "In dieser Gruppe gibt es keine Wörter.",
  "zh": "该群组中没有单词。"
 },
 "Верно!": {
  "en": "Correct!",
  "es": "¡Correcto!",
  "fr": "C’est juste !",
  "de": "Richtig!",
  "zh": "正确！"
 },
 "Во сколько напоминать о повторении?\nВыбери или пришли своё время в формате ЧЧ:ММ.": {
  "en": "When should I remind you to review?\nChoose one or send your time in the format HH:MM.",
  "es": "¿A qué hora recordar la repetición?\nElige una opción o envía tu hora en formato HH:MM.",
  "fr": "À quelle heure rappeler la révision ?\nChoisis ou envoie ton heure au format HH:MM.",
  "de": "Wann soll ich an die Wiederholung erinnern?\nWähle eine Option oder sende deine Zeit im Format HH:MM.",
  "zh": "什么时候提醒复习？\n请选择，或以 HH:MM 格式发送你的时间。"
 },
 "Выбери кнопкой или числом: <code>/timeout 45</code>, <code>/timeout off</code>, <code>/timeout auto</code>.": {
  "en": "Choose with a button or a number: <code>/timeout 45</code>, <code>/timeout off</code>, <code>/timeout auto</code>.",
  "es": "Elige con un botón o un número: <code>/timeout 45</code>, <code>/timeout off</code>, <code>/timeout auto</code>.",
  "fr": "Choisis avec un bouton ou un nombre : <code>/timeout 45</code>, <code>/timeout off</code>, <code>/timeout auto</code>.",
  "de": "Wähle mit einem Button oder einer Zahl: <code>/timeout 45</code>, <code>/timeout off</code>, <code>/timeout auto</code>.",
  "zh": "用按钮或数字选择：<code>/timeout 45</code>，<code>/timeout off</code>，<code>/timeout auto</code>。"
 },
 "Готово": {
  "en": "Done",
  "es": "Listo",
  "fr": "Terminé",
  "de": "Fertig",
  "zh": "完成"
 },
 "Групп пока нет. Пришли .txt файл со словами.": {
  "en": "No groups yet. Send a .txt file with words.",
  "es": "Aún no hay grupos. Envía un archivo .txt con palabras.",
  "fr": "Pas encore de groupes. Envoie un fichier .txt avec des mots.",
  "de": "Noch keine Gruppen. Sende eine .txt-Datei mit Wörtern.",
  "zh": "目前还没有群组。请发送包含单词的 .txt 文件。"
 },
 "Для текста нужно хотя бы 3 слова в этом профиле. Пришли .txt файл.": {
  "en": "For the text, you need at least 3 words in this profile. Send a .txt file.",
  "es": "Para el texto, necesitas al menos 3 palabras en este perfil. Envía un archivo .txt.",
  "fr": "Pour le texte, il faut au moins 3 mots dans ce profil. Envoie un fichier .txt.",
  "de": "Für den Text brauchst du in diesem Profil mindestens 3 Wörter. Sende eine .txt-Datei.",
  "zh": "在此资料中，文本至少需要 3 个单词。请发送 .txt 文件。"
 },
 "До какого навыка доводить слова {flag} (потолок лестницы: узнавание → воспроизводство → контекст → погружение):": {
  "en": "To what skill level should the words {flag} be taken (ladder ceiling: recognition → reproduction → context → immersion):",
  "es": "¿Hasta qué nivel de habilidad hay que llevar las palabras {flag} (techo de la escalera: reconocimiento → reproducción → contexto → inmersión):",
  "fr": "À quel niveau de compétence faut-il amener les mots {flag} (plafond de l’échelle : reconnaissance → reproduction → contexte → immersion) :",
  "de": "Auf welches Fähigkeitsniveau sollen die Wörter {flag} gebracht werden (Deckenwert der Leiter: Erkennen → Reproduzieren → Kontext → Eintauchen):",
  "zh": "单词 {flag} 要推进到什么技能水平（阶梯上限：认知 → 复述 → 语境 →沉浸）："
 },
 "Записал: {grade}": {
  "en": "Recorded: {grade}",
  "es": "Registrado: {grade}",
  "fr": "Enregistré : {grade}",
  "de": "Gespeichert: {grade}",
  "zh": "已记录：{grade}"
 },
 "Заполни пропуск": {
  "en": "Fill in the blank",
  "es": "Completa el espacio en blanco",
  "fr": "Complète la phrase",
  "de": "Fülle die Lücke",
  "zh": "填写空白处"
 },
 "Заполни пропуск (без перевода)": {
  "en": "Fill in the blank (no translation)",
  "es": "Completa el espacio en blanco (sin traducción)",
  "fr": "Complète la phrase (sans traduction)",
  "de": "Fülle die Lücke (ohne Übersetzung)",
  "zh": "填写空白处（不翻译）"
 },
 "Какое слово означает «{tr}»?": {
  "en": "Which word means «{tr}»?",
  "es": "¿Qué palabra significa «{tr}»?",
  "fr": "Quel mot signifie «{tr}» ?",
  "de": "Welches Wort bedeutet «{tr}»?",
  "zh": "«{tr}» 是什么意思？"
 },
 "Какой у тебя основной (родной) язык?": {
  "en": "What is your main (native) language?",
  "es": "¿Cuál es tu idioma principal (nativo)?",
  "fr": "Quelle est ta langue principale (maternelle) ?",
  "de": "Was ist deine Hauptsprache (Muttersprache)?",
  "zh": "你的主要（母语）语言是什么？"
 },
 "Какой у тебя уровень? Влияет на сложность примеров и объяснений.": {
  "en": "What is your level? It affects the difficulty of examples and explanations.",
  "es": "¿Cuál es tu nivel? Afecta la dificultad de los ejemplos y las explicaciones.",
  "fr": "Quel est ton niveau ? Cela influence la difficulté des exemples et des explications.",
  "de": "Wie ist dein Niveau? Es beeinflusst die Schwierigkeit der Beispiele und Erklärungen.",
  "zh": "你的水平是？这会影响例句和解释的难度。"
 },
 "Какой язык хочешь учить?": {
  "en": "What language do you want to learn?",
  "es": "¿Qué idioma quieres aprender?",
  "fr": "Quelle langue veux-tu apprendre ?",
  "de": "Welche Sprache möchtest du lernen?",
  "zh": "你想学习哪种语言？"
 },
 "Квиз уже завершён": {
  "en": "The quiz is already finished",
  "es": "El cuestionario ya ha terminado",
  "fr": "Le quiz est déjà terminé",
  "de": "Das Quiz ist bereits beendet",
  "zh": "测验已结束"
 },
 "Напоминание в {time}": {
  "en": "Reminder in {time}",
  "es": "Recordatorio en {time}",
  "fr": "Rappel dans {time}",
  "de": "Erinnerung in {time}",
  "zh": "将在 {time} 后提醒"
 },
 "Не нашёл ни одной пары «слово - перевод». Проверь формат файла.": {
  "en": "I couldn't find any pair “word - translation”. Check the file format.",
  "es": "No encontré ninguna pareja “palabra - traducción”. Revisa el formato del archivo.",
  "fr": "Je n’ai trouvé aucune paire « mot - traduction ». Vérifie le format du fichier.",
  "de": "Ich habe keine Paare „Wort - Übersetzung“ gefunden. Überprüfe das Dateiformat.",
  "zh": "未找到任何“单词 - 翻译”配对。请检查文件格式。"
 },
 "Не смог ответить сейчас, попробуй чуть позже 🙈": {
  "en": "Couldn't answer right now, try again a bit later 🙈",
  "es": "No pude responder ahora, inténtalo un poco más tarde 🙈",
  "fr": "Je n’ai pas pu répondre pour le moment, réessaie un peu plus tard 🙈",
  "de": "Ich konnte jetzt nicht antworten, versuch es später nochmal 🙈",
  "zh": "现在没能回答，稍后再试试 🙈"
 },
 "Не удалось сгенерировать текст, попробуй позже 🙈": {
  "en": "Couldn't generate the text, try again later 🙈",
  "es": "No se pudo generar el texto, inténtalo más tarde 🙈",
  "fr": "Impossible de générer le texte, réessaie plus tard 🙈",
  "de": "Konnte den Text nicht erstellen, versuch es später nochmal 🙈",
  "zh": "无法生成文本，请稍后再试 🙈"
 },
 "Неверный пароль. Попробуй ещё раз:": {
  "en": "Invalid password. Try again:",
  "es": "Contraseña incorrecta. Inténtalo de nuevo:",
  "fr": "Mot de passe invalide. Réessaie :",
  "de": "Ungültiges Passwort. Versuche es erneut:",
  "zh": "密码无效。请再试一次："
 },
 "Оцени кнопкой выше 👆": {
  "en": "Rate it with the button above 👆",
  "es": "Califícalo con el botón de arriba 👆",
  "fr": "Évalue-le avec le bouton ci-dessus 👆",
  "de": "Bewerte es mit dem Button oben 👆",
  "zh": "用上面的按钮评分 👆"
 },
 "Оцени, насколько вспомнил:": {
  "en": "Rate how much you remembered:",
  "es": "Califica cuánto recordaste:",
  "fr": "Évalue à quel point tu t’en souviens :",
  "de": "Bewerte, wie gut du dich erinnert hast:",
  "zh": "评价你记得有多少："
 },
 "Перевод: <i>{tr}</i>": {
  "en": "Translation: <i>{tr}</i>",
  "es": "Traducción: <i>{tr}</i>",
  "fr": "Traduction : <i>{tr}</i>",
  "de": "Übersetzung: <i>{tr}</i>",
  "zh": "翻译：<i>{tr}</i>"
 },
 "Повторение": {
  "en": "Repetition",
  "es": "Repetición",
  "fr": "Répétition",
  "de": "Wiederholung",
  "zh": "重复"
 },
 "Правильное написание: <b>{target}</b>": {
  "en": "Correct spelling: <b>{target}</b>",
  "es": "Ortografía correcta: <b>{target}</b>",
  "fr": "Orthographe correcte : <b>{target}</b>",
  "de": "Richtige Schreibweise: <b>{target}</b>",
  "zh": "正确拼写：<b>{target}</b>"
 },
 "Пришли текстовый файл <b>.txt</b> со словами.": {
  "en": "Send a text file <b>.txt</b> with words.",
  "es": "Envia un archivo de texto <b>.txt</b> con palabras.",
  "fr": "Envoie un fichier texte <b>.txt</b> avec des mots.",
  "de": "Sende eine Textdatei <b>.txt</b> mit Wörtern.",
  "zh": "发送包含单词的文本文件 <b>.txt</b>。"
 },
 "С возвращением! Справка — /help": {
  "en": "Welcome back! Help — /help",
  "es": "¡Bienvenido de nuevo! Ayuda — /help",
  "fr": "Bon retour ! Aide — /help",
  "de": "Willkommen zurück! Hilfe — /help",
  "zh": "欢迎回来！帮助 — /help"
 },
 "Сейчас нет активной сессии.": {
  "en": "No active session right now.",
  "es": "Ahora no hay una sesión activa.",
  "fr": "Aucune session active pour le moment.",
  "de": "Aktuell ist keine Sitzung aktiv.",
  "zh": "目前没有正在进行的会话。"
 },
 "Сколько слов в день выдавать в /review (сейчас <b>{cur}</b>)?\nВыбери или задай числом: <code>/limit 30</code>": {
  "en": "How many words per day to send in /review (currently <b>{cur}</b>)?\nChoose one or set a number: <code>/limit 30</code>",
  "es": "¿Cuántas palabras al día enviar en /review (ahora <b>{cur}</b>)?\nElige una opción o establece un número: <code>/limit 30</code>",
  "fr": "Combien de mots par jour envoyer dans /review (actuellement <b>{cur}</b>) ?\nChoisis une option ou définis un nombre : <code>/limit 30</code>",
  "de": "Wie viele Wörter pro Tag in /review senden (aktuell <b>{cur}</b>)?\nWähle eine Option oder setze eine Zahl: <code>/limit 30</code>",
  "zh": "在 /review 里每天发送多少个单词（当前 <b>{cur}</b>）？\n选择一个选项或输入数字：<code>/limit 30</code>"
 },
 "Слов больше нет.": {
  "en": "No more words.",
  "es": "No hay más palabras.",
  "fr": "Plus aucun mot.",
  "de": "Keine weiteren Wörter.",
  "zh": "没有更多单词了。"
 },
 "Слов пока нет. Пришли .txt файл со словами.": {
  "en": "No words yet. Send a .txt file with words.",
  "es": "Aún no hay palabras. Envía un archivo .txt con palabras.",
  "fr": "Pas encore de mots. Envoie un fichier .txt avec des mots.",
  "de": "Noch keine Wörter. Sende eine .txt-Datei mit Wörtern.",
  "zh": "还没有单词。请发送包含单词的 .txt 文件。"
 },
 "Сначала пройди /start 🙂": {
  "en": "First, go through /start 🙂",
  "es": "Primero, usa /start 🙂",
  "fr": "Commence par /start 🙂",
  "de": "Zuerst /start 🙂",
  "zh": "先去 /start 🙂"
 },
 "Твой основной (родной) язык — на нём бот даёт переводы, подсказки и фидбэк:": {
  "en": "Your main (native) language — in it the bot gives translations, hints, and feedback:",
  "es": "Tu idioma principal (nativo); en él el bot da traducciones, sugerencias y comentarios:",
  "fr": "Votre langue principale (maternelle) — c’est dans celle-ci que le bot fournit des traductions, des indices et des retours :",
  "de": "Deine Hauptsprache (Muttersprache) — in ihr gibt der Bot Übersetzungen, Hinweise und Feedback:",
  "zh": "你的主要（母语）语言——机器人会用它提供翻译、提示和反馈："
 },
 "Текст получился пустым, попробуй ещё раз.": {
  "en": "The text is empty—try again.",
  "es": "El texto está vacío; inténtalo de nuevo.",
  "fr": "Le texte est vide, essaie encore une fois.",
  "de": "Der Text ist leer—versuch es noch einmal.",
  "zh": "文本为空，请再试一次。"
 },
 "Тренировка": {
  "en": "Training",
  "es": "Entrenamiento",
  "fr": "Entraînement",
  "de": "Training",
  "zh": "训练"
 },
 "У тебя отличный старт — будущее «я» скажет спасибо. 🌱": {
  "en": "You’ve got a great start—your future self will thank you. 🌱",
  "es": "Tienes un gran comienzo: tu yo del futuro te lo agradecerá. 🌱",
  "fr": "Tu as un excellent départ—ton “moi” du futur te remerciera. 🌱",
  "de": "Du hast einen großartigen Start—dein zukünftiges Ich wird es dir danken. 🌱",
  "zh": "你开了个好头——未来的自己会感谢你。🌱"
 },
 "У тебя уже идёт сессия. Продолжить — /continue, завершить — /stop.": {
  "en": "You already have a session in progress. Continue — /continue, finish — /stop.",
  "es": "Ya tienes una sesión en curso. Continuar — /continue, finalizar — /stop.",
  "fr": "Vous avez déjà une session en cours. Continuer — /continue, terminer — /stop.",
  "de": "Du hast bereits eine laufende Sitzung. Fortsetzen — /continue, beenden — /stop.",
  "zh": "你已经在进行一个会话。继续——/continue，结束——/stop。"
 },
 "Удалено: {n}": {
  "en": "Deleted: {n}",
  "es": "Eliminado: {n}",
  "fr": "Supprimé : {n}",
  "de": "Gelöscht: {n}",
  "zh": "已删除：{n}"
 },
 "Удалить группу <b>{group}</b> и все её слова ({n})? Действие необратимо.": {
  "en": "Delete the group <b>{group}</b> and all its words ({n})? This action cannot be undone.",
  "es": "¿Eliminar el grupo <b>{group}</b> y todas sus palabras ({n})? Esta acción no se puede deshacer.",
  "fr": "Supprimer le groupe <b>{group}</b> et tous ses mots ({n}) ? Cette action est irréversible.",
  "de": "Lösche die Gruppe <b>{group}</b> und alle ihre Wörter ({n})? Diese Aktion kann nicht rückgängig gemacht werden.",
  "zh": "删除群组 <b>{group}</b> 以及其中所有单词（{n}）？此操作不可撤销。"
 },
 "Уровень для профиля {flag} (влияет на сложность примеров и объяснений):": {
  "en": "Level for profile {flag} (affects the difficulty of examples and explanations):",
  "es": "Nivel para el perfil {flag} (afecta la dificultad de los ejemplos y las explicaciones) :",
  "fr": "Niveau pour le profil {flag} (affecte la difficulté des exemples et des explications) :",
  "de": "Ebene für Profil {flag} (beeinflusst die Schwierigkeit der Beispiele und Erklärungen):",
  "zh": "个人资料 {flag} 的等级（会影响示例和解释的难度）："
 },
 "Уровень: {level}": {
  "en": "Level: {level}",
  "es": "Nivel: {level}",
  "fr": "Niveau : {level}",
  "de": "Ebene: {level}",
  "zh": "等级：{level}"
 },
 "Формат времени — ЧЧ:ММ, например 08:30.": {
  "en": "Time format is HH:MM, e.g. 08:30.",
  "es": "El formato de hora es HH:MM, por ejemplo 08:30.",
  "fr": "Le format de l’heure est HH:MM, par exemple 08:30.",
  "de": "Zeitformat: HH:MM, z. B. 08:30.",
  "zh": "时间格式为 HH:MM，例如 08:30。"
 },
 "воспроизв.": {
  "en": "playback",
  "es": "reproducción",
  "fr": "lecture",
  "de": "Wiedergabe",
  "zh": "播放"
 },
 "до воспроизводства": {
  "en": "until playback",
  "es": "hasta la reproducción",
  "fr": "jusqu’à la lecture",
  "de": "bis zur Wiedergabe",
  "zh": "直到播放结束"
 },
 "контекст": {
  "en": "context",
  "es": "contexto",
  "fr": "contexte",
  "de": "Kontext",
  "zh": "语境"
 },
 "перевод": {
  "en": "translation",
  "es": "traducción",
  "fr": "traduction",
  "de": "Übersetzung",
  "zh": "翻译"
 },
 "погружение": {
  "en": "immersion",
  "es": "inmersión",
  "fr": "immersion",
  "de": "Eintauchen",
  "zh": "沉浸"
 },
 "подсказка": {
  "en": "hint",
  "es": "pista",
  "fr": "indice",
  "de": "Hinweis",
  "zh": "提示"
 },
 "полная лестница (до погружения)": {
  "en": "full ladder (before immersion)",
  "es": "escalera completa (antes de la inmersión)",
  "fr": "échelle complète (avant l’immersion)",
  "de": "ganze Leiter (vor dem Eintauchen)",
  "zh": "完整阶梯（沉浸前）"
 },
 "только узнавание": {
  "en": "recognition only",
  "es": "solo reconocimiento",
  "fr": "reconnaissance seulement",
  "de": "nur Wiedererkennen",
  "zh": "仅识别"
 },
 "узнавание": {
  "en": "recognition",
  "es": "reconocimiento",
  "fr": "reconnaissance",
  "de": "Wiedererkennen",
  "zh": "识别"
 },
 "…и ещё {n}": {
  "en": "…and more {n}",
  "es": "…y más {n}",
  "fr": "…et encore {n}",
  "de": "…und noch {n}",
  "zh": "…还有 {n}"
 },
 "↩️ Возвращаемся к заданию:": {
  "en": "↩️ Back to the task:",
  "es": "↩️ Volvemos a la tarea:",
  "fr": "↩️ Retour à l’exercice :",
  "de": "↩️ Zurück zur Aufgabe:",
  "zh": "↩️ 回到任务："
 },
 "↩️ Продолжаем.": {
  "en": "↩️ We continue.",
  "es": "↩️ Seguimos.",
  "fr": "↩️ On continue.",
  "de": "↩️ Wir machen weiter.",
  "zh": "↩️ 继续。"
 },
 "⌛ Время вышло — вот слово:": {
  "en": "⌛ Time’s up — here’s the word:",
  "es": "⌛ Se acabó el tiempo — aquí está la palabra:",
  "fr": "⌛ Le temps est écoulé — voici le mot :",
  "de": "⌛ Zeit abgelaufen — hier ist das Wort:",
  "zh": "⌛ 时间到了——这个词是："
 },
 "⏰ Пора повторить {n} слов ({breakdown}). /review": {
  "en": "⏰ It’s time to repeat {n} words ({breakdown}). /review",
  "es": "⏰ Es hora de repetir {n} palabras ({breakdown}). /review",
  "fr": "⏰ Il est temps de répéter {n} mots ({breakdown}). /review",
  "de": "⏰ Jetzt ist es Zeit, {n} Wörter zu wiederholen ({breakdown}). /review",
  "zh": "⏰ 该重复 {n} 个单词了（{breakdown}）。/review"
 },
 "⏱ Через сколько секунд молчания бот сам показывает ответ (и засчитывает как «не вспомнил»).": {
  "en": "⏱ After how many seconds of silence the bot shows the answer on its own (and counts it as “didn’t remember”).",
  "es": "⏱ Después de cuántos segundos de silencio el bot muestra la respuesta por sí solo (y la cuenta como «no lo recordé»).",
  "fr": "⏱ Au bout de combien de secondes de silence le bot affiche automatiquement la réponse (et la compte comme «je ne m’en souviens pas»).",
  "de": "⏱ Nach wie vielen Sekunden ohne Antwort zeigt der Bot die Lösung automatisch an (und zählt das als „nicht erinnert“).",
  "zh": "⏱ 多少秒的静默后，机器人会自动显示答案（并计为“没想起来”）。"
 },
 "⏸ Выключить": {
  "en": "⏸ Turn off",
  "es": "⏸ Apagar",
  "fr": "⏸ Désactiver",
  "de": "⏸ Ausschalten",
  "zh": "⏸ 关闭"
 },
 "⏹ {kind} остановлено. Закрыто: {done}/{planned}.": {
  "en": "⏹ {kind} stopped. Closed: {done}/{planned}.",
  "es": "⏹ {kind} detenido. Cerrado: {done}/{planned}.",
  "fr": "⏹ {kind} arrêté. Fermé : {done}/{planned}.",
  "de": "⏹ {kind} gestoppt. Geschlossen: {done}/{planned}.",
  "zh": "⏹ {kind}已停止。已关闭：{done}/{planned}。"
 },
 "◀️ К группам": {
  "en": "◀️ To groups",
  "es": "◀️ A grupos",
  "fr": "◀️ Vers les groupes",
  "de": "◀️ Zu den Gruppen",
  "zh": "◀️ 去群组"
 },
 "◀️ Обычная тренировка": {
  "en": "◀️ Regular practice",
  "es": "◀️ Entrenamiento normal",
  "fr": "◀️ Entraînement régulier",
  "de": "◀️ Regelmäßiges Training",
  "zh": "◀️ 常规训练"
 },
 "◀️ Отмена": {
  "en": "◀️ Cancel",
  "es": "◀️ Cancelar",
  "fr": "◀️ Annuler",
  "de": "◀️ Abbrechen",
  "zh": "◀️ 取消"
 },
 "✅ Верно! {emoji}": {
  "en": "✅ Correct! {emoji}",
  "es": "✅ ¡Correcto! {emoji}",
  "fr": "✅ Correct ! {emoji}",
  "de": "✅ Richtig! {emoji}",
  "zh": "✅ 正确！{emoji}"
 },
 "✅ Дневной лимит: <b>{n}</b> слов в /review.": {
  "en": "✅ Daily limit: <b>{n}</b> words in /review.",
  "es": "✅ Límite diario: <b>{n}</b> palabras en /review.",
  "fr": "✅ Limite quotidienne : <b>{n}</b> mots dans /review.",
  "de": "✅ Tageslimit: <b>{n}</b> Wörter in /review.",
  "zh": "✅ 每日限额：/review 中<b>{n}</b>个单词。"
 },
 "✅ Добавил {n} слов ({flag} {code})": {
  "en": "✅ Added {n} words ({flag} {code})",
  "es": "✅ Añadí {n} palabras ({flag} {code})",
  "fr": "✅ J’ai ajouté {n} mots ({flag} {code})",
  "de": "✅ {n} Wörter hinzugefügt ({flag} {code})",
  "zh": "✅ 已添加{n}个单词（{flag} {code}）"
 },
 "✅ Доступ открыт!\n\nКакой язык хочешь учить?": {
  "en": "✅ Access granted!\n\nWhich language do you want to learn?",
  "es": "✅ ¡Acceso concedido!\\n\\n¿Qué idioma quieres aprender?",
  "fr": "✅ Accès accordé !\\n\\nQuelle langue veux-tu apprendre ?",
  "de": "✅ Zugriff gewährt!\\n\\nWelche Sprache möchtest du lernen?",
  "zh": "✅ 已开通访问！\\n\\n你想学哪种语言？"
 },
 "✅ Записал верно.": {
  "en": "✅ Saved correctly.",
  "es": "✅ Guardado correctamente.",
  "fr": "✅ Enregistré correctement.",
  "de": "✅ Richtig gespeichert.",
  "zh": "✅ 已正确保存。"
 },
 "✅ Урок пройден! Верно: {done}/{planned}.": {
  "en": "✅ Lesson completed! Correct: {done}/{planned}.",
  "es": "✅ ¡Lección completada! Correcto: {done}/{planned}.",
  "fr": "✅ Leçon terminée ! Correct : {done}/{planned}.",
  "de": "✅ Lektion abgeschlossen! Richtig: {done}/{planned}.",
  "zh": "✅ 课程已完成！正确：{done}/{planned}。"
 },
 "✍️ Набери это слово, чтобы закрепить написание:": {
  "en": "✍️ Type this word to practice writing:",
  "es": "✍️ Escribe esta palabra para fijar la escritura：",
  "fr": "✍️ Tape ce mot pour mémoriser l’orthographe :",
  "de": "✍️ Gib dieses Wort ein, um die Schreibweise zu festigen:",
  "zh": "✍️ 输入这个单词以巩固拼写："
 },
 "✍️ Набери это слово, чтобы запомнить написание:": {
  "en": "✍️ Type this word to remember the spelling:",
  "es": "✍️ Escribe esta palabra para recordar la ortografía:",
  "fr": "✍️ Tape ce mot pour mémoriser l’orthographe :",
  "de": "✍️ Tippe dieses Wort, um die Schreibweise zu merken:",
  "zh": "✍️ 输入这个单词以记住拼写："
 },
 "✍️ Продолжаем. Набери слово, чтобы закрепить написание: <b>{target}</b>": {
  "en": "✍️ Let’s continue. Type a word to reinforce the spelling: <b>{target}</b>",
  "es": "✍️ Continuamos. Escribe una palabra para reforzar la ortografía: <b>{target}</b>",
  "fr": "✍️ On continue. Tape un mot pour renforcer l’orthographe : <b>{target}</b>",
  "de": "✍️ Weiter geht’s. Tippe ein Wort, um die Schreibweise zu festigen: <b>{target}</b>",
  "zh": "✍️ 继续。输入一个单词来巩固拼写：<b>{target}</b>"
 },
 "❌ Верно: {emoji}{ans}": {
  "en": "❌ Correct: {emoji}{ans}",
  "es": "❌ Correcto: {emoji}{ans}",
  "fr": "❌ Juste : {emoji}{ans}",
  "de": "❌ Richtig: {emoji}{ans}",
  "zh": "❌ 正确：{emoji}{ans}"
 },
 "🆕 Новое слово: {emoji}<b>{term}</b> — {tr}": {
  "en": "🆕 New word: {emoji}<b>{term}</b> — {tr}",
  "es": "🆕 Nueva palabra: {emoji}<b>{term}</b> — {tr}",
  "fr": "🆕 Nouveau mot : {emoji}<b>{term}</b> — {tr}",
  "de": "🆕 Neues Wort: {emoji}<b>{term}</b> — {tr}",
  "zh": "🆕 新单词：{emoji}<b>{term}</b> — {tr}"
 },
 "🎉 Всё готово! Чтобы добавить слова — пришли <b>.txt-файл</b> «слово - перевод».\n\n{compliment}\n\nСправка — /help": {
  "en": "🎉 All set! To add words—send a <b>.txt file</b> «word - translation».\n\n{compliment}\n\nHelp — /help",
  "es": "🎉 ¡Listo! Para añadir palabras—envía un <b>archivo .txt</b> «palabra - traducción».\n\n{compliment}\n\nAyuda — /help",
  "fr": "🎉 C’est tout bon ! Pour ajouter des mots — envoie un <b>fichier .txt</b> « mot - traduction ».\n\n{compliment}\n\nAide — /help",
  "de": "🎉 Erledigt! Um Wörter hinzuzufügen—schick eine <b>.txt-Datei</b> „wort - übersetzung“.\n\n{compliment}\n\nHilfe — /help",
  "zh": "🎉 全部准备好了！要添加单词——发送一份 <b>.txt 文件</b> «单词 - 翻译»。\n\n{compliment}\n\n帮助 — /help"
 },
 "🎯 {n}/{total} · счёт {score}": {
  "en": "🎯 {n}/{total} · score {score}",
  "es": "🎯 {n}/{total} · puntuación {score}",
  "fr": "🎯 {n}/{total} · score {score}",
  "de": "🎯 {n}/{total} · Punktestand {score}",
  "zh": "🎯 {n}/{total} · 得分 {score}"
 },
 "🎯 Квиз (тест с вариантами)": {
  "en": "🎯 Quiz (test with options)",
  "es": "🎯 Quiz (prueba con opciones)",
  "fr": "🎯 Quiz (test avec des options)",
  "de": "🎯 Quiz (Test mit Optionen)",
  "zh": "🎯 测验（带选项的测试）"
 },
 "🎯 Квиз {flag}: выбери группу — вопросы с контекстом и вариантами ответа (до {limit}).": {
  "en": "🎯 Quiz {flag}: choose a group — questions with context and answer options (up to {limit}).",
  "es": "🎯 Quiz {flag}: elige un grupo: preguntas con contexto y opciones de respuesta (hasta {limit}).",
  "fr": "🎯 Quiz {flag} : choisis un groupe — des questions avec contexte et des options de réponse (jusqu’à {limit}).",
  "de": "🎯 Quiz {flag}: wähle eine Gruppe — Fragen mit Kontext und Antwortoptionen (bis {limit}).",
  "zh": "🎯 测验 {flag}：选择一个组——带语境的问题和答题选项（最多 {limit}）。"
 },
 "🎯 Квиз окончен! Счёт: <b>{score}/{total}</b>": {
  "en": "🎯 Quiz finished! Score: <b>{score}/{total}</b>",
  "es": "🎯 ¡El quiz ha terminado! Puntuación: <b>{score}/{total}</b>",
  "fr": "🎯 Le quiz est terminé ! Score : <b>{score}/{total}</b>",
  "de": "🎯 Quiz beendet! Punktestand: <b>{score}/{total}</b>",
  "zh": "🎯 测验结束！分数：<b>{score}/{total}</b>"
 },
 "🏁 Тренировка окончена! Отработано: {done}/{planned}.": {
  "en": "🏁 Training finished! Completed: {done}/{planned}.",
  "es": "🏁 ¡La práctica ha terminado! Realizado: {done}/{planned}.",
  "fr": "🏁 Entraînement terminé ! Effectué : {done}/{planned}.",
  "de": "🏁 Training beendet! Erledigt: {done}/{planned}.",
  "zh": "🏁 训练结束！完成：{done}/{planned}。"
 },
 "🏋️ Тренировка группы {flag} (не влияет на план и напоминания):": {
  "en": "🏋️ Group training {flag} (does not affect the plan and reminders):",
  "es": "🏋️ Entrenamiento del grupo {flag} (no afecta al plan ni a los recordatorios) :",
  "fr": "🏋️ Entraînement du groupe {flag} (n’affecte pas le plan ni les rappels) :",
  "de": "🏋️ Gruppentraining {flag} (hat keinen Einfluss auf den Plan und die Erinnerungen):",
  "zh": "🏋️ 组训练 {flag}（不影响计划和提醒）："
 },
 "🏋️ Тренировка: {n} слов × {k} техник ({m} заданий). Поехали!\nЗавершить досрочно — /stop": {
  "en": "🏋️ Training: {n} words × {k} techniques ({m} tasks). Let’s go!\\nFinish early — /stop",
  "es": "🏋️ Práctica: {n} palabras × {k} técnicas ({m} tareas). ¡Vamos!\\nTerminar antes — /stop",
  "fr": "🏋️ Entraînement : {n} mots × {k} techniques ({m} tâches). C’est parti !\\nTerminer plus tôt — /stop",
  "de": "🏋️ Training: {n} Wörter × {k} Techniken ({m} Aufgaben). Los geht’s !\\nFrühzeitig beenden — /stop",
  "zh": "🏋️ 训练：{n} 个单词 × {k} 种技巧（{m} 个任务）。出发！\\n提前结束 — /stop"
 },
 "👀": {
  "en": "👀",
  "es": "👀",
  "fr": "👀",
  "de": "👀",
  "zh": "👀"
 },
 "👀 Ок, показываю:": {
  "en": "👀 Okay, showing:",
  "es": "👀 Bien, mostrando:",
  "fr": "👀 D’accord, je montre :",
  "de": "👀 Okay, ich zeige:",
  "zh": "👀 好的，我来展示："
 },
 "👀 Правильно так:": {
  "en": "👀 Correct like this:",
  "es": "👀 Correcto así:",
  "fr": "👀 Correct comme ça :",
  "de": "👀 Richtig so:",
  "zh": "👀 正确答案是："
 },
 "📂 Слова по группам {flag} — выбери группу:": {
  "en": "📂 Words by group {flag} — choose a group:",
  "es": "📂 Palabras por grupo {flag} — elige un grupo:",
  "fr": "📂 Mots par groupe {flag} — choisis un groupe :",
  "de": "📂 Wörter nach Gruppe {flag} — wähle eine Gruppe:",
  "zh": "📂 按组划分的单词 {flag}——选择一个组："
 },
 "📍 {done}/{total} · осталось {rem} · 🧭 {skill}": {
  "en": "📍 {done}/{total} · {rem} left · 🧭 {skill}",
  "es": "📍 {done}/{total} · quedan {rem} · 🧭 {skill}",
  "fr": "📍 {done}/{total} · il reste {rem} · 🧭 {skill}",
  "de": "📍 {done}/{total} · noch {rem} übrig · 🧭 {skill}",
  "zh": "📍 {done}/{total} · 还剩 {rem} · 🧭 {skill}"
 },
 "📖 <b>Текст</b> ({flag}):": {
  "en": "📖 <b>Text</b> ({flag}):",
  "es": "📖 <b>Texto</b> ({flag}):",
  "fr": "📖 <b>Texte</b> ({flag}) :",
  "de": "📖 <b>Text</b> ({flag}):",
  "zh": "📖 <b>文本</b>（{flag}）："
 },
 "📖 Готовлю текст на твоих словах…": {
  "en": "📖 Preparing the text using your words…",
  "es": "📖 Preparando el texto con tus palabras…",
  "fr": "📖 Je prépare le texte avec tes mots…",
  "de": "📖 Ich bereite den Text mit deinen Wörtern vor…",
  "zh": "📖 正在用你的词来生成文本……"
 },
 "📖 Текст на слова (рециклинг)": {
  "en": "📖 Text on words (recycling)",
  "es": "📖 Texto sobre palabras (reciclaje)",
  "fr": "📖 Texte sur les mots (recyclage)",
  "de": "📖 Text zu Wörtern (Recycling)",
  "zh": "📖 词汇文本（回收复用）"
 },
 "📚 Группы ({flag}):\n{lines}\n\n/review — начать план": {
  "en": "📚 Groups ({flag}):\n{lines}\n\n/review — start plan",
  "es": "📚 Grupos ({flag}):\n{lines}\n\n/review — iniciar plan",
  "fr": "📚 Groupes ({flag}) :\n{lines}\n\n/review — démarrer le plan",
  "de": "📚 Gruppen ({flag}):\n{lines}\n\n/review — Plan starten",
  "zh": "📚 分组（{flag}）：\n{lines}\n\n/review — 开始计划"
 },
 "📥 <b>Загрузка слов</b> — пришли <b>.txt файл</b>. В подписи можно указать язык и группу, например: <code>es Цвета</code>.\n\n<b>Формат</b> (одна пара на строку):\n<code>mostaza - горчица\nazul - синий\n# Семья\nhermano - брат</code>\n\n• Разделитель: <code> - </code>, <code>;</code> или табуляция.\n• <b>Первая строка без дефиса</b> = тема на весь файл (тогда не дроблю по темам сам).\n• Строка с <code>#</code> задаёт группу для последующих слов.\n• Язык — из подписи/первого токена <code>es|en</code>, иначе язык по умолчанию.\n• Слова без группы бот сам распределит по темам.": {
  "en": "📥 <b>Loading words</b> — send a <b>.txt file</b>. In the caption you can specify a language and a group, for example: <code>es Colors</code>.\n\n<b>Format</b> (one pair per line):\n<code>mostaza - горчица\nazul - синий\n# Familia\nhermano - брат</code>\n\n• Separator: <code> - </code>, <code>;</code> or tab.\n• <b>The first line without a dash</b> = the topic for the whole file (then I don’t split by topics myself).\n• A line starting with <code>#</code> sets the group for the following words.\n• Language — from the caption / first token <code>es|en</code>, otherwise the default language.\n• Words without a group will be distributed by the bot across topics.",
  "es": "📥 <b>Cargando palabras</b> — envía un <b>.txt</b>. En el título puedes indicar el idioma y el grupo, por ejemplo: <code>es Colores</code>.\n\n<b>Formato</b> (un par por línea):\n<code>mostaza - горчица\nazul - синий\n# Familia\nhermano - hermano</code>\n\n• Separador: <code> - </code>, <code>;</code> o tabulación.\n• <b>La primera línea sin guion</b> = tema para todo el archivo (entonces no divido por temas por mi cuenta).\n• La línea con <code>#</code> define el grupo para las palabras siguientes.\n• El idioma se toma del título / del primer token <code>es|en</code>; si no, el idioma predeterminado.\n• Las palabras sin grupo el bot las repartirá por temas.",
  "fr": "📥 <b>Chargement des mots</b> — envoie un <b>fichier .txt</b>. Dans la légende, tu peux indiquer une langue et un groupe, par exemple : <code>es Couleurs</code>.\n\n<b>Format</b> (une paire par ligne) :\n<code>mostaza - горчица\nazul - синий\n# Famille\nhermano - frère</code>\n\n• Séparateur : <code> - </code>, <code>;</code> ou une tabulation.\n• <b>La première ligne sans tiret</b> = le thème pour tout le fichier (alors je ne découpe pas moi-même par thèmes).\n• La ligne avec <code>#</code> définit le groupe pour les mots suivants.\n• La langue — à partir de la légende / du premier token <code>es|en</code>, sinon la langue par défaut.\n• Les mots sans groupe seront répartis par le bot selon les thèmes.",
  "de": "📥 <b>Wörter werden geladen</b> — sende eine <b>.txt-Datei</b>. In der Beschreibung kannst du eine Sprache und eine Gruppe angeben, z. B.: <code>es Farben</code>.\n\n<b>Format</b> (ein Paar pro Zeile):\n<code>mostaza - горчица\nazul - синий\n# Familie\nhermano - Bruder</code>\n\n• Trennzeichen: <code> - </code>, <code>;</code> oder Tabulator.\n• <b>Die erste Zeile ohne Bindestrich</b> = Thema für die ganze Datei (dann teile ich nicht selbst nach Themen auf).\n• Eine Zeile mit <code>#</code> setzt die Gruppe für die nachfolgenden Wörter.\n• Sprache — aus der Beschreibung / dem ersten Token <code>es|en</code>, sonst die Standardsprache.\n• Wörter ohne Gruppe verteilt der Bot automatisch auf die Themen.",
  "zh": "📥 <b>正在加载单词</b> — 请发送一个 <b>.txt 文件</b>。在标题中你可以注明语言和分组，例如：<code>es 颜色</code>。\n\n<b>格式</b>（每行一对）：\n<code>mostaza - горчица\nazul - синий\n# 家庭\nhermano - брат</code>\n\n• 分隔符：<code> - </code>、<code>;</code> 或制表符。\n• <b>第一行不带破折号</b> = 整个文件的主题（这样我不会自己按主题拆分）。\n• 含 <code>#</code> 的行会为后续单词设置分组。\n• 语言——来自标题/第一个 token <code>es|en</code>，否则使用默认语言。\n• 没有分组的单词会由机器人按主题自动分配。"
 },
 "🔀 Все вперемешку": {
  "en": "🔀 Mixed up",
  "es": "🔀 Todo mezclado",
  "fr": "🔀 Tout mélangé",
  "de": "🔀 Alles durcheinander",
  "zh": "🔀 全部打乱"
 },
 "🔒 Введи пароль для доступа к боту:": {
  "en": "🔒 Enter a password to access the bot:",
  "es": "🔒 Introduce una contraseña para acceder al bot:",
  "fr": "🔒 Saisis un mot de passe pour accéder au bot :",
  "de": "🔒 Gib ein Passwort ein, um auf den Bot zuzugreifen:",
  "zh": "🔒 输入密码以访问机器人："
 },
 "🗑 Да, удалить {n}": {
  "en": "🗑 Yes, delete {n}",
  "es": "🗑 Sí, eliminar {n}",
  "fr": "🗑 Oui, supprimer {n}",
  "de": "🗑 Ja, {n} löschen",
  "zh": "🗑 是的，删除 {n}"
 },
 "🗑 Удалено {n} слов группы «{group}».": {
  "en": "🗑 Deleted {n} words from the group «{group}».",
  "es": "🗑 Se eliminaron {n} palabras del grupo «{group}».",
  "fr": "🗑 {n} mots supprimés du groupe «{group}».",
  "de": "🗑 {n} Wörter aus der Gruppe «{group}» gelöscht.",
  "zh": "🗑 已从组 «{group}» 删除 {n} 个单词。"
 },
 "🗑 Удалено {n} слов. Групп больше нет.": {
  "en": "🗑 Deleted {n} words. No groups left.",
  "es": "🗑 Se eliminaron {n} palabras. Ya no quedan grupos.",
  "fr": "🗑 {n} mots supprimés. Plus aucun groupe.",
  "de": "🗑 {n} Wörter gelöscht. Keine Gruppen mehr vorhanden.",
  "zh": "🗑 已删除 {n} 个单词。已没有组。"
 },
 "🗑 Удалить группу": {
  "en": "🗑 Delete the group",
  "es": "🗑 Eliminar el grupo",
  "fr": "🗑 Supprimer le groupe",
  "de": "🗑 Gruppe löschen",
  "zh": "🗑 删除该组"
 },
 "🗓️ План {flag}: {parts} ({m} заданий). Начинаем!\nЗавершить досрочно — /stop": {
  "en": "🗓️ Plan {flag}: {parts} ({m} tasks). Let’s start!\nFinish early — /stop",
  "es": "🗓️ Plan {flag}: {parts} ({m} tareas). ¡Empezamos!\nTerminar antes — /stop",
  "fr": "🗓️ Plan {flag} : {parts} ({m} tâches). On commence !\nTerminer plus tôt — /stop",
  "de": "🗓️ Plan {flag}: {parts} ({m} Aufgaben). Los geht’s!\nFrühzeitig beenden — /stop",
  "zh": "🗓️ {flag} 计划：{parts}（{m} 个任务）。开始！\n提前结束 — /stop"
 },
 "🤖 Авто": {
  "en": "🤖 Auto",
  "es": "🤖 Automático",
  "fr": "🤖 Auto",
  "de": "🤖 Auto",
  "zh": "🤖 自动"
 },
 "🧠 <b>Vocab bot</b> — интервальное повторение (EN + ES)\n\n<b>/lang</b> — активный изучаемый профиль; команды ниже работают с ним\n<b>/base</b> — основной (родной) язык — на нём переводы/подсказки\n<b>/review</b> [код] — ежедневный план повторения\n<b>/continue</b> — вернуться к текущему заданию, если отвлёкся\n<b>/stop</b> — завершить текущую сессию досрочно\n<b>/groups</b> — тренировка группы, 🎯 квиз или 📖 текст на словах (бонус, не влияет на план)\n<b>/words</b> — слова по группам списком, удаление группы\n<b>/mode</b> — направление проверки (для активного профиля)\n<b>/level</b> — уровень сложности (для активного профиля)\n<b>/limit</b> — сколько слов в день выдавать в /review\n<b>/timeout</b> — тайм-аут авто-показа ответа (или выключить)\n\n📥 Чтобы добавить слова — пришли <b>.txt файл</b> (формат: «слово - перевод», первая строка без дефиса = тема на весь файл).\n\n💡 В сессии пиши ответ текстом. Ошибся или молчишь — сразу покажу слово с примером и попрошу набрать его для закрепления; позже переспрошу ещё раз.\n🆕 Новое слово сначала показываю для знакомства (без проверки), реальный тест по нему — на следующий день.\n❓ Можно задать вопрос про язык (грамматика, значение, «как будет…») — прямо в сессии или вне её; бот ответит и вернёт к заданию.\n🤔 Не помнишь ответ — напиши «не знаю», покажу правильный.": {
  "en": "🧠 <b>Vocab bot</b> — spaced repetition (EN + ES)\n\n<b>/lang</b> — active learning profile; commands below work with it\n<b>/base</b> — primary (native) language; on it the translations/prompts\n<b>/review</b> [code] — daily review plan\n<b>/continue</b> — go back to the current task if you got distracted\n<b>/stop</b> — end the current session early\n<b>/groups</b> — group training, 🎯 quiz, or 📖 words text (bonus, doesn’t affect the plan)\n<b>/words</b> — words by groups as a list, delete the group\n<b>/mode</b> — check direction (for the active profile)\n<b>/level</b> — difficulty level (for the active profile)\n<b>/limit</b> — how many words per day to show in /review\n<b>/timeout</b> — timeout for auto-answer showing (or turn it off)\n\n📥 To add words — send a <b>.txt file</b> (format: «word - translation», first line without a dash = topic for the whole file).\n\n💡 In the session, write your answer as text. Made a mistake or you’re silent — I’ll immediately show the word with an example and ask you to type it to lock it in; later I’ll ask again.\n🆕 I show a new word first for familiarization (without testing); the real test on it is the next day.\n❓ You can ask a question about the language (grammar, meaning, «how will it be…») — right in the session or outside it; the bot will answer and then return to the task.\n🤔 Don’t remember the answer — write «I don’t know», I’ll show the correct one.",
  "es": "🧠 <b>Vocab bot</b> — repetición espaciada (EN + ES)\n\n<b>/lang</b> — perfil de estudio activo; los comandos de abajo funcionan con él\n<b>/base</b> — idioma principal (nativo); en él van las traducciones/indicaciones\n<b>/review</b> [código] — plan diario de repaso\n<b>/continue</b> — volver a la tarea actual si te distraíste\n<b>/stop</b> — finalizar la sesión actual antes de tiempo\n<b>/groups</b> — entrenamiento por grupos, 🎯 cuestionario o 📖 texto con palabras (bono, no afecta el plan)\n<b>/words</b> — palabras por grupos en forma de lista, eliminar el grupo\n<b>/mode</b> — dirección de la comprobación (para el perfil activo)\n<b>/level</b> — nivel de dificultad (para el perfil activo)\n<b>/limit</b> — cuántas palabras al día mostrar en /review\n<b>/timeout</b> — tiempo de espera para mostrar la respuesta automática (o desactivarlo)\n\n📥 Para añadir palabras — envía un <b>archivo .txt</b> (formato: «palabra - traducción», la primera línea sin guion = tema para todo el archivo).\n\n💡 En la sesión, escribe tu respuesta en texto. Te equivocaste o te quedaste en silencio — te mostraré la palabra con un ejemplo y te pediré que la escribas para fijarla; más tarde te la volveré a preguntar.\n🆕 Primero muestro una palabra nueva para conocerla (sin comprobar); el test real sobre ella es al día siguiente.\n❓ Puedes hacer una pregunta sobre el idioma (gramática, significado, «cómo será…») — dentro de la sesión o fuera; el bot responderá y luego volverá a la tarea.\n🤔 No recuerdas la respuesta — escribe «no lo sé», te mostraré la correcta.",
  "fr": "🧠 <b>Vocab bot</b> — répétition espacée (EN + ES)\n\n<b>/lang</b> — profil d’apprentissage actif ; les commandes ci-dessous fonctionnent avec lui\n<b>/base</b> — langue principale (native) ; les traductions/indications sont dans cette langue\n<b>/review</b> [code] — plan de révision quotidien\n<b>/continue</b> — revenir à la tâche en cours si tu t’es déconcentré\n<b>/stop</b> — terminer la session actuelle plus tôt\n<b>/groups</b> — entraînement de groupe, 🎯 quiz ou 📖 texte sur des mots (bonus, n’affecte pas le plan)\n<b>/words</b> — mots par groupes en liste, supprimer le groupe\n<b>/mode</b> — sens de vérification (pour le profil actif)\n<b>/level</b> — niveau de difficulté (pour le profil actif)\n<b>/limit</b> — combien de mots par jour afficher dans /review\n<b>/timeout</b> — délai d’affichage de la réponse automatique (ou le désactiver)\n\n📥 Pour ajouter des mots — envoie un <b>fichier .txt</b> (format : « mot - traduction », première ligne sans tiret = thème pour tout le fichier).\n\n💡 Pendant la session, écris ta réponse en texte. Tu as fait une erreur ou tu restes silencieux — je te montre tout de suite le mot avec un exemple et je te demande de l’écrire pour le mémoriser ; plus tard je te le reposerai.\n🆕 Un nouveau mot est d’abord montré pour te familiariser (sans test) ; le vrai test dessus est le lendemain.\n❓ Tu peux poser une question sur la langue (grammaire, sens, « comment ça se dit… ») — directement dans la session ou en dehors ; le bot répondra puis reprendra la tâche.\n🤔 Tu ne te souviens pas de la réponse — écris « je ne sais pas », je te montrerai la bonne.",
  "de": "🧠 <b>Vocab bot</b> — Karteikarten-Wiederholung (EN + ES)\n\n<b>/lang</b> — aktives Lernprofil; die Befehle unten funktionieren damit\n<b>/base</b> — Haupt-/Muttersprache; darauf basieren Übersetzungen/Hinweise\n<b>/review</b> [Code] — täglicher Wiederholungsplan\n<b>/continue</b> — zum aktuellen Aufgabe zurückkehren, wenn du abgelenkt wurdest\n<b>/stop</b> — die aktuelle Sitzung vorzeitig beenden\n<b>/groups</b> — Training in Gruppen, 🎯 Quiz oder 📖 Text mit Wörtern (Bonus, beeinflusst den Plan nicht)\n<b>/words</b> — Wörter nach Gruppen als Liste, Gruppe löschen\n<b>/mode</b> — Prüfungsrichtung (für das aktive Profil)\n<b>/level</b> — Schwierigkeitsgrad (für das aktive Profil)\n<b>/limit</b> — wie viele Wörter pro Tag in /review ausgegeben werden\n<b>/timeout</b> — Timeout für das automatische Anzeigen der Antwort (oder ausschalten)\n\n📥 Um Wörter hinzuzufügen — sende eine <b>.txt-Datei</b> (Format: «Wort - Übersetzung», erste Zeile ohne Bindestrich = Thema für die ganze Datei).\n\n💡 In der Sitzung schreibe deine Antwort als Text. Hast du einen Fehler gemacht oder bist du still — ich zeige dir sofort das Wort mit Beispiel und bitte dich, es zum Merken einzugeben; später frage ich es nochmal.\n🆕 Ein neues Wort zeige ich zuerst zum Kennenlernen (ohne Abfrage); der echte Test dazu kommt am nächsten Tag.\n❓ Du kannst eine Frage zur Sprache stellen (Grammatik, Bedeutung, „wie wird es sein…“) — direkt in der Sitzung oder außerhalb; der Bot antwortet und geht dann zurück zur Aufgabe.\n🤔 Erinnerst du dich nicht an die Antwort — schreib „ich weiß es nicht“, dann zeige ich dir die richtige.",
  "zh": "🧠 <b>Vocab bot</b> — 间隔重复（EN + ES）\n\n<b>/lang</b> — 当前学习配置；下面的命令都基于它\n<b>/base</b> — 主要（母语）语言；翻译/提示也用它\n<b>/review</b> [代码] — 每日复习计划\n<b>/continue</b> — 如果你分心了，返回当前题目\n<b>/stop</b> — 提前结束当前会话\n<b>/groups</b> — 组训练、🎯 小测或 📖 单词文本（加分项，不影响计划）\n<b>/words</b> — 按组列出单词，删除组\n<b>/mode</b> — 检查方向（适用于当前配置）\n<b>/level</b> — 难度等级（适用于当前配置）\n<b>/limit</b> — 在 /review 中每天要给出多少个单词\n<b>/timeout</b> — 自动显示答案的超时（或关闭）\n\n📥 要添加单词——发送 <b>.txt 文件</b>（格式：«单词 - 翻译»，第一行不带连字符 = 整个文件的主题）。\n\n💡 在会话中用文本写答案。答错或不说话——我会立刻展示带例句的单词，并请你把它打出来以便巩固；之后我还会再问一次。\n🆕 新单词我会先为熟悉而展示（不做检测）；对它的正式测试在第二天。\n❓ 你可以在语言方面提问（语法、含义、«怎么说会是…»）——可以在会话中或会话外；机器人会回答，然后回到当前任务。\n🤔 如果不记得答案——写“我不知道”，我会给出正确答案。"
 },
 "Ежедневный план повторения": {
  "en": "Daily review plan",
  "es": "Plan diario de repaso",
  "fr": "Plan de révision quotidien",
  "de": "Täglicher Wiederholplan",
  "zh": "每日复习计划"
 },
 "Продолжить текущую сессию": {
  "en": "Continue current session",
  "es": "Continuar la sesión actual",
  "fr": "Continuer la session en cours",
  "de": "Aktuelle Sitzung fortsetzen",
  "zh": "继续当前学习"
 },
 "Тренировка · квиз · текст": {
  "en": "Drill · quiz · text",
  "es": "Práctica · quiz · texto",
  "fr": "Entraînement · quiz · texte",
  "de": "Übung · Quiz · Text",
  "zh": "练习 · 测验 · 文字"
 },
 "Завершить сессию": {
  "en": "Finish session",
  "es": "Finalizar sesión",
  "fr": "Terminer la session",
  "de": "Sitzung beenden",
  "zh": "结束学习"
 },
 "Слова по группам": {
  "en": "Words by groups",
  "es": "Palabras por grupos",
  "fr": "Mots par groupes",
  "de": "Wörter nach Gruppen",
  "zh": "按组学习单词"
 },
 "Активный изучаемый язык": {
  "en": "Active study language",
  "es": "Idioma activo de estudio",
  "fr": "Langue d’étude active",
  "de": "Aktive Lernsprache",
  "zh": "当前学习语言"
 },
 "Основной (родной) язык": {
  "en": "Native language",
  "es": "Idioma nativo",
  "fr": "Langue maternelle",
  "de": "Muttersprache",
  "zh": "母语"
 },
 "Уровень лестницы навыков": {
  "en": "Skill ladder level",
  "es": "Nivel de escalera de habilidades",
  "fr": "Niveau de l’échelle de compétences",
  "de": "Stufen-Niveau der Skills",
  "zh": "能力阶梯等级"
 },
 "Сложность (CEFR)": {
  "en": "Difficulty (CEFR)",
  "es": "Dificultad (CEFR)",
  "fr": "Difficulté (CEFR)",
  "de": "Schwierigkeit (CEFR)",
  "zh": "难度（CEFR）"
 },
 "Слов в день": {
  "en": "Words per day",
  "es": "Palabras al día",
  "fr": "Mots par jour",
  "de": "Wörter pro Tag",
  "zh": "每日单词数"
 },
 "Тайм-аут показа ответа": {
  "en": "Answer reveal timeout",
  "es": "Tiempo de mostrar la respuesta",
  "fr": "Délai d’affichage de la réponse",
  "de": "Zeit bis Antwort angezeigt wird",
  "zh": "答案显示延时"
 },
 "Справка": {
  "en": "Help",
  "es": "Ayuda",
  "fr": "Aide",
  "de": "Hilfe",
  "zh": "帮助"
 }
}
