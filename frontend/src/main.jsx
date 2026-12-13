import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowDown, ArrowLeft, ArrowRight, Check, ClipboardList, Clock3,
  Flag, Leaf, LockKeyhole, LogIn, LogOut, MapPin, QrCode,
  Route as RouteIcon, Sprout, Trophy, Users, X,
} from "lucide-react";
import { api, clock, codeFromInput } from "./api";
import "./style.css";

const entryUrl = new URL(window.location.href);
const scannedCode = entryUrl.pathname.match(/^\/scan\/([a-f0-9-]+)\/?$/i)?.[1];
const requestedRoute = Number(entryUrl.searchParams.get("route")) || null;
const routeApi = (id, suffix = "") => "routes/" + id + "/" + suffix;
const position = (number) => String(number).padStart(2, "0");

function Brand() {
  return <a className="brand" href="/" aria-label="АгроСлед — главная"><span><Sprout size={24} /></span>АгроСлед</a>;
}

function AuthDialog({ mode, setMode, onLogin }) {
  const box = useRef(null);
  const title = mode === "register" ? "Создайте команду" : "Вход в команду";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const dialog = box.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  useEffect(() => setError(""), [mode]);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = Object.fromEntries(new FormData(event.currentTarget));
      await api("session/");
      const session = await api("auth/" + mode + "/", data);
      setMode(null);
      onLogin(session.user);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <dialog ref={box} onCancel={() => setMode(null)}>
    <button className="icon-button dialog-close" aria-label="Закрыть" onClick={() => setMode(null)}><X size={21}/></button>
    <div className="eyebrow"><Users size={15}/> Кабинет участника</div>
    <h2>{title}</h2>
    <form onSubmit={submit} className="form" key={mode}>
      {mode === "register" && <label>Название команды<input autoComplete="organization" name="team_name" required minLength={2} maxLength={60}/></label>}
      <label>Логин<input autoComplete="username" name="username" required maxLength={150}/></label>
      <label>Пароль<input autoComplete={mode === "register" ? "new-password" : "current-password"} name="password" type="password" required minLength={mode === "register" ? 8 : undefined} maxLength={128}/></label>
      {error && <p className="notice error" role="alert">{error}</p>}
      <button className="button primary" disabled={busy}>{busy ? "Подождите…" : mode === "register" ? "Зарегистрироваться" : "Войти"}<ArrowRight size={17}/></button>
    </form>
    <button className="text-button" onClick={() => setMode(mode === "register" ? "login" : "register")}>
      {mode === "register" ? "Уже есть аккаунт? Войти" : "Нет команды? Зарегистрироваться"}
    </button>
  </dialog>;
}

function Steps() {
  return <aside className="steps">
    <span className="steps-mark"><Flag size={23}/></span>
    <h3>Как пройти квест</h3>
    <ol>
      <li><Users/><div><strong>Соберите команду</strong><p>Капитан создаёт один аккаунт для всей команды.</p></div></li>
      <li><QrCode/><div><strong>Открывайте QR-коды</strong><p>Ищите отмеченные точки по порядку и сканируйте коды камерой.</p></div></li>
      <li><Trophy/><div><strong>Набирайте баллы</strong><p>За верные ответы начисляются баллы. При равенстве решает время.</p></div></li>
    </ol>
  </aside>;
}

function Stats({ detail }) {
  const run = detail?.run;
  const [elapsed, setElapsed] = useState(run?.duration_seconds || 0);
  useEffect(() => {
    const baseline = Date.now();
    const update = () => setElapsed((run?.duration_seconds || 0) + (
      run && !run.finished_at ? Math.floor((Date.now() - baseline) / 1000) : 0
    ));
    update();
    if (!run || run.finished_at) return;
    const timer = setInterval(update, 500);
    return () => clearInterval(timer);
  }, [run]);
  const stationCount = run?.stations.length ?? detail?.stations.length ?? "—";
  const points = run?.total_points ?? (detail ? detail.stations.reduce((sum, item) => sum + item.points, 0) : "—");
  return <div className="stats">
    <div><span className="stat-icon"><RouteIcon/></span><div><strong>{run ? run.completed + " / " + stationCount : stationCount}</strong><small>{run ? "Точек пройдено" : "Точки маршрута"}</small></div></div>
    <div><span className="stat-icon"><Trophy/></span><div><strong>{run ? run.score + " / " + points : points}</strong><small>{run ? "Баллы команды" : "Максимум баллов"}</small></div></div>
    <div><span className="stat-icon"><Clock3/></span><div><strong>{run ? clock(elapsed) : "На время"}</strong><small>{run?.finished_at ? "Время на финише" : run ? "С момента старта" : "От старта до финиша"}</small></div></div>
  </div>;
}

function StationList({ stations }) {
  return <ol className="stations">
    {stations.map((station, index) => <li className={station.status || ""} key={station.number}>
      <span className="station-number">{station.status === "complete" ? <Check size={18}/> : position(index + 1)}</span>
      <div className="station-info">
        <h3>{station.title}</h3>
        <p><MapPin size={14}/>{station.location}</p>
        {station.status === "complete" && station.explanation && <p className="station-explanation">{station.explanation}</p>}
      </div>
      <span className="points">{station.status === "complete" ? station.earned + " / " : ""}{station.points} б.</span>
      {station.status === "locked" && <LockKeyhole className="station-end" size={17} aria-label="Точка закрыта"/>}
    </li>)}
  </ol>;
}

function Challenge({ current, code, setCode, busy, onScan, onAnswer }) {
  const [choice, setChoice] = useState(null);
  if (current.question) {
    return <section className="challenge">
      <div className="eyebrow"><ClipboardList size={16}/> Задание · {current.points} б.</div>
      <form className="form" onSubmit={(event) => { event.preventDefault(); onAnswer(current.id, choice); }}>
        <fieldset><legend><h3>{current.question}</h3></legend>
          <div className="options">{current.options.map((option, index) =>
            <label key={option} className={choice === index ? "selected" : ""}>
              <input type="radio" name="answer" checked={choice === index} onChange={() => setChoice(index)}/>
              {option}
            </label>
          )}</div>
        </fieldset>
        <button className="button primary" type="submit" disabled={choice === null || busy}>Отправить ответ<ArrowRight size={17}/></button>
      </form>
    </section>;
  }
  return <section className="challenge">
    <div className="eyebrow"><QrCode size={16}/> Текущая точка</div>
    <h3>{current.title}</h3>
    <p>Откройте QR-код камерой телефона или введите код с карточки точки.</p>
    <form className="scan-form form" onSubmit={(event) => { event.preventDefault(); onScan(codeFromInput(code)); }}>
      <label className="sr-only" htmlFor="code">Код или ссылка точки</label>
      <input id="code" placeholder="Код или ссылка точки" value={code} onChange={(event) => setCode(event.target.value)} required maxLength={300}/>
      <button className="button primary" disabled={busy}>Открыть<QrCode size={18}/></button>
    </form>
  </section>;
}

function Leaderboard({ route, back }) {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!route) return;
    const controller = new AbortController();
    const timeout = setTimeout(async () => {
      try {
        setError("");
        setResult(await api(routeApi(route.id, "leaderboard/?") + new URLSearchParams({ q: query }), undefined, controller.signal));
      } catch (failure) {
        if (failure.name !== "AbortError") setError(failure.message);
      }
    }, query ? 150 : 0);
    return () => { clearTimeout(timeout); controller.abort(); };
  }, [route, query]);

  return <main className="shell leaderboard">
    <button className="text-button" onClick={back}><ArrowLeft size={17}/> К маршруту</button>
    <div className="eyebrow"><Trophy size={17}/> Результаты квеста</div>
    <h1>Рейтинг команд</h1>
    <p>Сначала учитываются баллы, при равенстве — время прохождения.</p>
    <label className="form search">Поиск по названию команды<input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Название команды"/></label>
    {error ? <p className="notice error" role="alert">{error}</p> : result === null ? <p role="status">Загружаем результаты…</p> :
      result.length ? <div className="table-wrap"><table>
        <thead><tr><th>Место</th><th>Команда</th><th>Баллы</th><th>Время</th></tr></thead>
        <tbody>{result.map((item) => <tr key={item.rank}><td><span className={item.rank === 1 ? "rank top-rank" : "rank"}>{item.rank}</span></td><th scope="row">{item.team}</th><td><strong>{item.score}</strong></td><td>{clock(item.duration_seconds)}</td></tr>)}</tbody>
      </table></div> : <p className="notice">{query ? "Команды с таким названием не найдены." : "На этом маршруте пока никто не финишировал."}</p>}
  </main>;
}

function App() {
  const [user, setUser] = useState(null);
  const [routes, setRoutes] = useState([]);
  const [routeId, setRouteId] = useState(requestedRoute);
  const [detail, setDetail] = useState(null);
  const [mode, setMode] = useState(null);
  const [page, setPage] = useState(window.location.hash === "#rating" ? "rating" : "quest");
  const [code, setCode] = useState(scannedCode || "");
  const [pendingScan, setPendingScan] = useState(scannedCode || "");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [status, setStatus] = useState("loading");
  const [busy, setBusy] = useState(false);

  async function load(account = user) {
    try {
      setStatus("loading");
      setError("");
      const available = await api("routes/");
      const selected = available.find((route) => route.id === routeId) || available[0];
      setRoutes(available);
      setRouteId(selected?.id ?? null);
      const data = selected ? await api(routeApi(selected.id)) : null;
      setDetail(data);
      setStatus("ready");
      if (pendingScan && requestedRoute !== selected?.id) {
        setError("Маршрут этого QR-кода недоступен.");
        setPendingScan("");
        setCode("");
      } else if (pendingScan && !account) {
        setMode("login");
      }
    } catch (failure) {
      setStatus("error");
      setError(failure.message);
    }
  }

  async function initialize() {
    try {
      const session = await api("session/");
      setUser(session.user);
      await load(session.user);
    } catch (failure) {
      setStatus("error");
      setError(failure.message);
    }
  }

  useEffect(() => { initialize(); }, []);
  useEffect(() => {
    function restorePage() {
      setPage(window.location.hash === "#rating" ? "rating" : "quest");
    }
    window.addEventListener("hashchange", restorePage);
    return () => window.removeEventListener("hashchange", restorePage);
  }, []);

  useEffect(() => {
    if (!pendingScan || !detail?.run || status !== "ready" || !user?.team) return;
    setPendingScan("");
    scan(pendingScan);
  }, [pendingScan, detail?.run, status, user]);

  function go(next) {
    window.history.pushState(null, "", next === "rating" ? "#rating" : "#quest");
    setPage(next);
    window.scrollTo(0, 0);
  }

  function scrollToRoute() {
    if (page === "rating") go("quest");
    requestAnimationFrame(() => document.getElementById("route")?.scrollIntoView({ behavior: "smooth" }));
  }

  async function changeRoute(id) {
    setStatus("loading");
    setError("");
    setNotice("");
    setPendingScan("");
    setCode("");
    try {
      setRouteId(id);
      setDetail(await api(routeApi(id)));
      setStatus("ready");
    } catch (failure) {
      setError(failure.message);
      setStatus("error");
    }
  }

  async function perform(suffix, body, onSuccess) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const run = await api(routeApi(detail.id, suffix), body);
      setDetail((previous) => ({ ...previous, run }));
      onSuccess?.(run);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  function start() {
    if (!user) { setMode("register"); return; }
    scrollToRoute();
    if (!detail.run) perform("start/", {});
  }

  function scan(value) {
    perform("scan/", { code: value }, () => {
      setCode("");
      if (scannedCode) window.history.replaceState(null, "", "/");
      scrollToRoute();
    });
  }

  function answer(id, option) {
    perform("visits/" + id + "/answer/", { option }, (run) => {
      const station = run.stations.find((item) => item.id === id);
      setNotice(station.correct ? "Верно! Начислено " + station.earned + " б." : "Ответ принят. За эту точку начислено 0 б.");
    });
  }

  async function signOut() {
    try {
      await api("auth/logout/", {});
      setUser(null);
      setNotice("");
      await load(null);
    } catch (failure) {
      setError(failure.message);
    }
  }

  const run = detail?.run;
  const stations = run?.stations || detail?.stations || [];
  const current = stations.find((station) => station.status === "current");

  return <>
    <header className="header"><div className="shell header-inner">
      <Brand/>
      <nav aria-label="Разделы">
        <button className={page === "quest" ? "active" : ""} onClick={scrollToRoute}><RouteIcon size={17}/>Маршрут</button>
        <button className={page === "rating" ? "active" : ""} onClick={() => go("rating")}><Trophy size={17}/>Рейтинг</button>
      </nav>
      <div className="account">
        {user ? <><span className="account-name">{user.team?.name || (user.organizer ? "Организатор" : user.username)}</span>
          {user.organizer && <a className="text-button" href="/admin/">Админ-панель</a>}
          <button className="button outline icon-button" onClick={signOut} aria-label="Выйти"><LogOut size={18}/></button>
        </> : <button className="button outline" onClick={() => setMode("login")}><LogIn size={17}/>Войти</button>}
      </div>
    </div></header>
    {page === "rating" && detail ? <Leaderboard route={detail} back={scrollToRoute} key={detail.id}/> :
      <main className="shell">
        <section className="hero">
          <div className="hero-content">
            <div className="eyebrow hero-label"><MapPin size={16}/> Кампус РГАУ–МСХА</div>
            <h1>АгроСлед</h1>
            <p className="hero-subtitle">Командный квест<br/>по Тимирязевке</p>
            <p className="hero-copy">Пройдите маршрут по кампусу, откройте задания по QR-кодам и проверьте свои знания об агрономии.</p>
            <div className="hero-actions">
              <button className="button lime" onClick={start} disabled={busy || status !== "ready" || (!detail?.ready && !run) || Boolean(user && !user.team)}>
                {run?.finished_at ? "Смотреть результат" : run ? "Моё прохождение" : "Начать квест"}<ArrowRight size={19}/>
              </button>
              <button className="button glass" onClick={scrollToRoute}>Смотреть маршрут<ArrowDown size={17}/></button>
            </div>
          </div>
          <span className="hero-credit">Иллюстрация</span>
        </section>
        <Stats detail={detail}/>
        <section className="route-grid" id="route">
          <div>
            <div className="eyebrow"><RouteIcon size={17}/> Полевой маршрут</div>
            <h2>Точки маршрута</h2>
            {routes.length > 1 && <label className="route-select">Маршрут<select value={routeId || ""} onChange={(event) => changeRoute(Number(event.target.value))}>
              {routes.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
            </select></label>}
            {detail && <p className="section-copy"><strong>{detail.title}</strong> · {detail.description}</p>}
            {status === "loading" && <p role="status">Загружаем маршрут…</p>}
            {status === "ready" && !detail && <p className="notice">Организатор ещё не опубликовал маршрут.</p>}
            {error && <p className="notice error" role="alert">{error} {status === "error" && <button className="text-button" onClick={initialize}>Повторить</button>}</p>}
            {notice && <p className="notice success" role="status">{notice}</p>}
            {status === "ready" && pendingScan && !run && user?.team && <p className="notice">QR-код готов. Нажмите «Начать квест», чтобы запустить таймер.</p>}
            {detail && !detail.ready && !run && <p className="notice">Организатор ещё готовит задания.</p>}
            {run?.finished_at && <div className="finish"><Trophy size={25}/><div><h3>Маршрут пройден!</h3><p>{run.score} из {run.total_points} б. · {clock(run.duration_seconds)}</p></div><button className="button primary" onClick={() => go("rating")}>К рейтингу<ArrowRight size={17}/></button></div>}
            {status === "ready" && current && <Challenge key={current.id} current={current} code={code} setCode={setCode} busy={busy} onScan={scan} onAnswer={answer}/>}
            <StationList stations={stations}/>
          </div>
          <Steps/>
        </section>
      </main>}
    <footer><div className="shell footer-inner"><span><Leaf size={17}/> АгроСлед</span><p>Учебный проект РГАУ–МСХА</p><a href="/admin/">Вход для организатора</a></div></footer>
    {mode && <AuthDialog mode={mode} setMode={setMode} onLogin={(account) => { setUser(account); load(account); }}/>}
  </>;
}

createRoot(document.getElementById("root")).render(<App/>);

