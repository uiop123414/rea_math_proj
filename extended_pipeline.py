#!/usr/bin/env python3
"""
Расширенный анализ вакансий для ОДНОГО периода (декабрь 2024)
С динамикой внутри месяца, географическим и корпоративным разрезами
"""

import argparse
import os
import re
import json
import math
import zipfile
from datetime import datetime

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from tqdm import tqdm
import yaml

from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA, NMF
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer

import folium
from folium.plugins import MarkerCluster
from geopy.geocoders import Nominatim
from time import sleep


# ---------------------------
# Utilities
# ---------------------------

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def now_str():
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

def safe_read_csv(path, encoding="utf-8"):
    for enc in [encoding, "utf-8-sig", "cp1251", "latin1"]:
        try:
            return pd.read_csv(path, encoding=enc)
        except Exception:
            continue
    return pd.read_csv(path)

def normalize_city(s: str) -> str:
    if pd.isna(s):
        return np.nan
    s = str(s).strip()
    s = re.sub(r"\s+", " ", s)
    return s

def normalize_employer(s: str) -> str:
    if pd.isna(s):
        return np.nan
    s = str(s).strip()
    s = re.sub(r"\s+", " ", s)
    return s

def is_nonempty_str(x):
    return isinstance(x, str) and x.strip() != ""

def detect_column(df: pd.DataFrame, candidates):
    cols = {c.lower(): c for c in df.columns}
    for cand in candidates:
        for low, orig in cols.items():
            if low == cand.lower() or cand.lower() in low:
                return orig
    return None

def pick_columns(df: pd.DataFrame, cfg_cols: dict):
    picked = {}
    picked["published_at"] = cfg_cols.get("published_at") or detect_column(df, ["published_at", "created_at", "date", "published"])
    picked["city"] = cfg_cols.get("city") or detect_column(df, ["area_name", "city", "location", "area"])
    picked["employer"] = cfg_cols.get("employer") or detect_column(df, ["employer_name", "employer", "company"])
    picked["description"] = cfg_cols.get("description") or detect_column(df, ["description", "snippet", "responsibility"])
    picked["experience"] = cfg_cols.get("experience") or detect_column(df, ["experience_name", "experience"])
    picked["schedule"] = cfg_cols.get("schedule") or detect_column(df, ["schedule_name", "schedule"])
    picked["employment"] = cfg_cols.get("employment") or detect_column(df, ["employment_name", "employment"])
    picked["skills"] = cfg_cols.get("skills") or detect_column(df, ["key_skills", "skills"])
    picked["salary_from"] = cfg_cols.get("salary_from") or detect_column(df, ["salary_from", "from"])
    picked["salary_to"] = cfg_cols.get("salary_to") or detect_column(df, ["salary_to", "to"])
    picked["salary_currency"] = cfg_cols.get("salary_currency") or detect_column(df, ["salary_currency", "currency"])
    return picked

def parse_skills(val):
    if pd.isna(val):
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    s = str(val).strip()
    if not s:
        return []
    if (s.startswith("[") and s.endswith("]")) or (s.startswith("{") and s.endswith("}")):
        try:
            obj = json.loads(s)
            if isinstance(obj, list):
                out = []
                for it in obj:
                    if isinstance(it, dict) and "name" in it:
                        out.append(str(it["name"]).strip())
                    else:
                        out.append(str(it).strip())
                return [x for x in out if x]
        except Exception:
            pass
    parts = re.split(r"[,\n;/|]+", s)
    parts = [p.strip() for p in parts if p.strip()]
    return parts

def salary_mid(from_v, to_v):
    if pd.isna(from_v) and pd.isna(to_v):
        return np.nan
    if pd.isna(from_v):
        return float(to_v)
    if pd.isna(to_v):
        return float(from_v)
    return (float(from_v) + float(to_v)) / 2.0

def clean_salary(x):
    if pd.isna(x):
        return np.nan
    if isinstance(x, (int, float, np.integer, np.floating)):
        return float(x)
    s = str(x).replace("\u00a0", " ").replace(" ", "")
    s = re.sub(r"[^\d\.]", "", s)
    if not s:
        return np.nan
    try:
        return float(s)
    except Exception:
        return np.nan

def compute_llm_flags(text: str, skills: list):
    txt = (text or "").lower()
    skills_l = " ".join([str(x).lower() for x in (skills or [])])
    blob = txt + " " + skills_l
    llm_terms = [
        "llm", "gpt", "chatgpt", "openai", "claude", "gemini",
        "prompt", "prompt engineering", "rag", "retrieval",
        "langchain", "llama", "mistral", "transformer", "bert"
    ]
    return int(any(t in blob for t in llm_terms))

def preprocess_text(s: str) -> str:
    if not is_nonempty_str(s):
        return ""
    s = s.lower()
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"http\S+", " ", s)
    s = re.sub(r"[^a-zа-я0-9\s\-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

RU_STOP = set("""
и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только ее мне было вот от меня еще нет о из ему теперь когда даже ну вдруг ли если уже или ни быть был него до вас нибудь опять уж вам ведь там потом себя ничего ей может они тут где есть надо ней для мы тебя их чем была сам чтоб без будто чего раз тоже себе под будет ж тогда кто этот того потому этого какой совсем ним здесь этом один почти мой тем чтобы нее кажется сейчас были куда зачем всех никогда можно при наконец два об другой хоть после над больше тот через эти нас про всего них какая много разве три эту моя впрочем хорошо свою этой перед иногда лучше чуть том нельзя такой им более всегда конечно всю между
""".split())

def pragmatic_flags(text: str):
    t = (text or "").lower()
    return {
        "mentions_remote": int(any(k in t for k in ["удален", "remote", "remotely", "работа из дома"])),
        "mentions_hybrid": int("гибрид" in t or "hybrid" in t),
        "mentions_office": int("офис" in t),
        "mentions_test_task": int(any(k in t for k in ["тестов", "test task", "тестовое задание"])),
        "mentions_dms": int("дмс" in t),
        "mentions_education": int(any(k in t for k in ["обучен", "курс", "сертифик", "conference"])),
        "mentions_overtime": int(any(k in t for k in ["переработ", "overtime", "дежурств"])),
    }


# ---------------------------
# Loading
# ---------------------------

def load_dataset(cfg):
    import glob
    glob_pat = cfg["data"]["input_glob"]
    enc = cfg["data"].get("encoding", "utf-8")

    paths = sorted(glob.glob(glob_pat))
    if not paths:
        raise FileNotFoundError(f"No CSV found: {glob_pat}")

    dfs = []
    for p in paths:
        df = safe_read_csv(p, encoding=enc)
        df["_source_file"] = os.path.basename(p)
        dfs.append(df)

    df = pd.concat(dfs, ignore_index=True)
    cols = pick_columns(df, cfg.get("columns", {}))

    missing = [k for k, v in cols.items() if k in ["published_at", "city", "employer"] and v is None]
    if missing:
        raise ValueError(f"Cannot detect: {missing}")

    out = pd.DataFrame()
    out["published_at"] = pd.to_datetime(df[cols["published_at"]], errors="coerce", utc=True).dt.tz_convert(None)
    out["city"] = df[cols["city"]].apply(normalize_city)
    out["employer"] = df[cols["employer"]].apply(normalize_employer)
    out["description"] = df[cols["description"]].fillna("").astype(str) if cols["description"] else ""
    out["experience"] = df[cols["experience"]] if cols["experience"] else np.nan
    out["schedule"] = df[cols["schedule"]] if cols["schedule"] else np.nan
    out["employment"] = df[cols["employment"]] if cols["employment"] else np.nan

    if cols["skills"] and cols["skills"] in df.columns:
        out["skills"] = df[cols["skills"]].apply(parse_skills)
    else:
        out["skills"] = [[] for _ in range(len(df))]

    if cols["salary_from"] and cols["salary_from"] in df.columns:
        out["salary_from"] = df[cols["salary_from"]].apply(clean_salary)
    else:
        out["salary_from"] = np.nan

    if cols["salary_to"] and cols["salary_to"] in df.columns:
        out["salary_to"] = df[cols["salary_to"]].apply(clean_salary)
    else:
        out["salary_to"] = np.nan

    if cols["salary_currency"] and cols["salary_currency"] in df.columns:
        out["salary_currency"] = df[cols["salary_currency"]].astype(str).str.upper()
    else:
        out["salary_currency"] = "RUR"

    out.loc[~out["salary_currency"].isin(["RUR", "RUB"]), ["salary_from", "salary_to"]] = np.nan
    out["salary_mid"] = [salary_mid(f, t) for f, t in zip(out["salary_from"], out["salary_to"])]

    out["text_clean"] = out["description"].apply(preprocess_text)
    out["skills_count"] = out["skills"].apply(lambda x: len(x) if isinstance(x, list) else 0)
    out["desc_len"] = out["description"].apply(lambda x: len(x) if isinstance(x, str) else 0)
    out["llm_flag"] = [compute_llm_flags(t, s) for t, s in zip(out["description"], out["skills"])]

    flags_df = pd.DataFrame([pragmatic_flags(t) for t in out["description"]])
    out = pd.concat([out, flags_df], axis=1)

    def exp_bucket(x):
        s = str(x).lower()
        if "без" in s or "no" in s:
            return "junior"
        if "1" in s or "3" in s:
            return "middle"
        if "6" in s or "senior" in s:
            return "senior"
        return "unknown"

    out["exp_bucket"] = out["experience"].apply(exp_bucket)
    out = out.dropna(subset=["published_at", "city", "employer"]).copy()
    out = out[out["city"].astype(str).str.len() > 0].copy()
    out = out[out["employer"].astype(str).str.len() > 0].copy()

    return out

def filter_excluded_cities(df: pd.DataFrame, cfg):
    """Исключает города из чёрного списка (точное совпадение + regex паттерны)"""
    exclude_list = cfg.get("filters", {}).get("exclude_cities", [])
    exclude_patterns = cfg.get("filters", {}).get("exclude_city_patterns", [])
    
    if not exclude_list and not exclude_patterns:
        return df
    
    initial_count = len(df)
    mask = pd.Series([True] * len(df), index=df.index)
    
    # Фильтр по точному совпадению городов
    if exclude_list:
        exclude_normalized = [str(c).strip().lower() for c in exclude_list]
        city_match = df["city"].str.lower().str.strip().isin(exclude_normalized)
        mask &= ~city_match
    
    # Фильтр по паттернам (regex) - для "ОАЭ", "Украина" и т.п.
    if exclude_patterns:
        for pattern in exclude_patterns:
            pattern_match = df["city"].str.contains(pattern, case=False, na=False, regex=True)
            mask &= ~pattern_match
    
    df_filtered = df[mask].copy()
    excluded_count = initial_count - len(df_filtered)
    
    if excluded_count > 0:
        print(f"🚫 Исключено вакансий из чёрного списка городов: {excluded_count}")
        # Показываем топ-10 исключённых городов
        excluded_cities = df[~mask]["city"].value_counts().head(15)
        for city, count in excluded_cities.items():
            print(f"   - {city}: {count} вакансий")
    
    return df_filtered

# ---------------------------
# Quality & ranking
# ---------------------------

def compute_quality(df: pd.DataFrame) -> pd.DataFrame:
    q = np.zeros(len(df), dtype=float)
    has_salary = df["salary_mid"].notna().astype(int)
    has_range = (df["salary_from"].notna() & df["salary_to"].notna()).astype(int)

    q += 20 * has_salary
    q += 8 * has_range

    desc_len = df["desc_len"].clip(0, 6000)
    q += np.clip(desc_len / 200.0, 0, 20)
    q += np.clip(df["skills_count"].astype(float), 0, 15)

    q += 5 * df["mentions_remote"]
    q += 3 * df["mentions_hybrid"]
    q += 3 * df["mentions_dms"]
    q += 3 * df["mentions_education"]
    q -= 8 * df["mentions_test_task"]
    q -= 5 * df["mentions_overtime"]

    q = np.clip(q, 0, 100)
    df = df.copy()
    df["quality_score"] = q
    return df

def employer_ranking(df: pd.DataFrame, cfg, out_dir):
    min_n = cfg["filters"]["min_employer_vacancies"]
    top_n = cfg["filters"]["top_n_employers"]
    
    g = df.groupby("employer").agg(
        n=("employer", "size"),
        share_salary=("salary_mid", lambda x: float(x.notna().mean())),
        median_salary=("salary_mid", "median"),
        mean_quality=("quality_score", "mean"),
        share_remote=("mentions_remote", "mean"),
        share_llm=("llm_flag", "mean"),
        redflag_test=("mentions_test_task", "mean"),
        redflag_overtime=("mentions_overtime", "mean"),
    ).reset_index()

    agg = g[g["n"] >= min_n].copy()

    if len(agg) == 0:
        print(f"⚠️  Нет работодателей с >= {min_n} вакансиями")
        return pd.DataFrame()

    def z(x):
        x = x.astype(float)
        if x.std(ddof=0) == 0:
            return x * 0
        return (x - x.mean()) / x.std(ddof=0)

    score = (
        0.35 * z(agg["mean_quality"]) +
        0.25 * z(agg["median_salary"].fillna(agg["median_salary"].median())) +
        0.15 * z(agg["share_salary"]) +
        0.10 * z(agg["share_remote"]) +
        0.05 * z(agg["share_llm"]) -
        0.07 * z(agg["redflag_test"]) -
        0.03 * z(agg["redflag_overtime"])
    )

    global_mean = float(score.mean()) if len(score) else 0.0
    m = 20.0
    shrunk = (agg["n"] * score + m * global_mean) / (agg["n"] + m)

    agg["candidate_score_raw"] = score
    agg["candidate_score"] = shrunk
    agg = agg.sort_values("candidate_score", ascending=False).head(top_n)

    ensure_dir(out_dir)
    agg.to_csv(os.path.join(out_dir, "employer_ranking.csv"), index=False, encoding="utf-8-sig")
    
    # График топ-10
    top10 = agg.head(10).copy()
    if len(top10) > 0:
        plt.figure(figsize=(12, 7))
        plt.barh(range(len(top10)), top10["candidate_score"], color="#3498db", edgecolor="black")
        plt.yticks(range(len(top10)), top10["employer"])
        plt.xlabel("Candidate Score (нормализованный)")
        plt.title("Топ-10 работодателей (с точки зрения кандидата)")
        plt.gca().invert_yaxis()
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, "..", "figures", "top_employers.png"), dpi=200)
        plt.close()
    
    return agg


# ---------------------------
# Динамика внутри месяца (6)
# ---------------------------

def daily_dynamics(df, out_dir):
    """Общая динамика числа вакансий, качества и содержания по дням"""
    df = df.copy()
    df['date'] = pd.to_datetime(df['published_at'])
    
    # ФИЛЬТР: оставляем только декабрь 2025
    df = df[(df['date'].dt.year == 2025) & (df['date'].dt.month == 12)].copy()
    
    if len(df) == 0:
        print("⚠️  Нет данных за декабрь 2025 для динамики")
        return None
    
    df['day_of_month'] = df['date'].dt.day

    daily = df.groupby('day_of_month').agg(
        vacancies=('city', 'size'),
        mean_quality=('quality_score', 'mean'),
        share_llm=('llm_flag', 'mean'),
        share_remote=('mentions_remote', 'mean'),
        mean_desc_len=('desc_len', 'mean'),
        median_salary=('salary_mid', 'median')
    ).reset_index().sort_values('day_of_month')

    ensure_dir(out_dir)
    daily.to_csv(os.path.join(out_dir, 'daily_dynamics.csv'), index=False, encoding='utf-8-sig')

    fig_dir = os.path.join(out_dir, '..', 'figures')
    ensure_dir(fig_dir)

    # График 1: Количество вакансий ПО ДНЯМ МЕСЯЦА
    plt.figure(figsize=(14, 6))
    plt.plot(daily['day_of_month'], daily['vacancies'], marker='o', linewidth=2, 
             markersize=8, color='#e74c3c', markeredgecolor='black', markeredgewidth=1)
    plt.fill_between(daily['day_of_month'], daily['vacancies'], alpha=0.3, color='#e74c3c')
    plt.title('Динамика числа вакансий внутри декабря 2025 (по дням месяца)', 
              fontsize=14, fontweight='bold')
    plt.xlabel('День месяца (декабрь)', fontsize=12, fontweight='bold')
    plt.ylabel('Количество вакансий', fontsize=12, fontweight='bold')
    plt.xticks(range(1, 32))
    plt.xlim(0.5, 31.5)
    plt.grid(alpha=0.3, axis='y')
    plt.tight_layout()
    plt.savefig(os.path.join(fig_dir, 'daily_vacancies.png'), dpi=200)
    plt.close()

    # График 2: Качество вакансий (ОТДЕЛЬНЫЙ, НА ВСЮ ШИРИНУ)
    plt.figure(figsize=(14, 6))
    plt.plot(daily['day_of_month'], daily['mean_quality'], marker='o', color='#3498db', 
             linewidth=2.5, markersize=8, markeredgecolor='black', markeredgewidth=1)
    plt.fill_between(daily['day_of_month'], daily['mean_quality'], alpha=0.2, color='#3498db')
    plt.title('Динамика качества вакансий (декабрь 2025)', fontsize=14, fontweight='bold')
    plt.xlabel('День месяца (декабрь)', fontsize=12, fontweight='bold')
    plt.ylabel('Средний quality_score', fontsize=12, fontweight='bold')
    plt.xticks(range(1, 32))
    plt.xlim(0.5, 31.5)
    plt.grid(alpha=0.3, axis='both')
    plt.tight_layout()
    plt.savefig(os.path.join(fig_dir, 'daily_quality.png'), dpi=200)
    plt.close()
    
    # График 3: Доля LLM/GenAI (ОТДЕЛЬНЫЙ, НА ВСЮ ШИРИНУ)
    plt.figure(figsize=(14, 6))
    plt.plot(daily['day_of_month'], daily['share_llm'] * 100, marker='o', color='#9b59b6', 
             linewidth=2.5, markersize=8, markeredgecolor='black', markeredgewidth=1)
    plt.fill_between(daily['day_of_month'], daily['share_llm'] * 100, alpha=0.2, color='#9b59b6')
    plt.title('Доля вакансий с LLM/GenAI (декабрь 2025)', fontsize=14, fontweight='bold')
    plt.xlabel('День месяца (декабрь)', fontsize=12, fontweight='bold')
    plt.ylabel('% вакансий', fontsize=12, fontweight='bold')
    plt.xticks(range(1, 32))
    plt.xlim(0.5, 31.5)
    plt.grid(alpha=0.3, axis='both')
    plt.tight_layout()
    plt.savefig(os.path.join(fig_dir, 'daily_llm.png'), dpi=200)
    plt.close()

    return daily


# ---------------------------
# Географический разрез (7-8)
# ---------------------------

def city_dynamics(df, cfg, out_dir):
    """Динамика по топ-городам"""
    df = df.copy()
    df['date'] = pd.to_datetime(df['published_at']).dt.date
    
    top_n = cfg['filters']['top_n_cities']
    top_cities = df['city'].value_counts().head(top_n).index.tolist()
    sub = df[df['city'].isin(top_cities)].copy()
    
    daily_city = sub.groupby(['date', 'city']).agg(
        vacancies=('city', 'size'),
        mean_quality=('quality_score', 'mean'),
        median_salary=('salary_mid', 'median'),
        share_llm=('llm_flag', 'mean')
    ).reset_index()
    
    ensure_dir(out_dir)
    daily_city.to_csv(os.path.join(out_dir, 'daily_city_dynamics.csv'), index=False, encoding='utf-8-sig')
    
    # Сравнительный график городов
    fig_dir = os.path.join(out_dir, '..', 'figures')
    ensure_dir(fig_dir)
    
    # График: Медианная зарплата по топ-городам
    top5 = df['city'].value_counts().head(5).index.tolist()
    city_stats = df[df['city'].isin(top5)].groupby('city').agg(
        n=('city', 'size'),
        median_salary=('salary_mid', 'median'),
        share_llm=('llm_flag', 'mean'),
        share_remote=('mentions_remote', 'mean'),
        mean_quality=('quality_score', 'mean')
    ).reset_index().sort_values('n', ascending=False)
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    axes[0, 0].barh(range(len(city_stats)), city_stats['median_salary'], color='#3498db', edgecolor='black')
    axes[0, 0].set_yticks(range(len(city_stats)))
    axes[0, 0].set_yticklabels(city_stats['city'])
    axes[0, 0].set_xlabel('Медианная зарплата, ₽')
    axes[0, 0].set_title('Сравнение зарплат (топ-5 городов)')
    axes[0, 0].invert_yaxis()
    
    axes[0, 1].barh(range(len(city_stats)), city_stats['share_llm'] * 100, color='#9b59b6', edgecolor='black')
    axes[0, 1].set_yticks(range(len(city_stats)))
    axes[0, 1].set_yticklabels(city_stats['city'])
    axes[0, 1].set_xlabel('% вакансий с LLM')
    axes[0, 1].set_title('Доля LLM-навыков')
    axes[0, 1].invert_yaxis()
    
    axes[1, 0].barh(range(len(city_stats)), city_stats['share_remote'] * 100, color='#27ae60', edgecolor='black')
    axes[1, 0].set_yticks(range(len(city_stats)))
    axes[1, 0].set_yticklabels(city_stats['city'])
    axes[1, 0].set_xlabel('% remote вакансий')
    axes[1, 0].set_title('Доля удалённой работы')
    axes[1, 0].invert_yaxis()
    
    axes[1, 1].barh(range(len(city_stats)), city_stats['mean_quality'], color='#f39c12', edgecolor='black')
    axes[1, 1].set_yticks(range(len(city_stats)))
    axes[1, 1].set_yticklabels(city_stats['city'])
    axes[1, 1].set_xlabel('Quality score')
    axes[1, 1].set_title('Качество вакансий')
    axes[1, 1].invert_yaxis()
    
    plt.tight_layout()
    plt.savefig(os.path.join(fig_dir, 'city_comparison.png'), dpi=200)
    plt.close()
    
    return daily_city, city_stats


# ---------------------------
# Корпоративный разрез (9)
# ---------------------------

def employer_dynamics(df, cfg, out_dir):
    """Динамика по топ-работодателям"""
    df = df.copy()
    df['date'] = pd.to_datetime(df['published_at']).dt.date
    
    top_n = cfg['filters']['top_n_employers']
    top_employers = df['employer'].value_counts().head(10).index.tolist()
    sub = df[df['employer'].isin(top_employers)].copy()
    
    daily_emp = sub.groupby(['date', 'employer']).agg(
        vacancies=('employer', 'size'),
        mean_quality=('quality_score', 'mean')
    ).reset_index()
    
    ensure_dir(out_dir)
    daily_emp.to_csv(os.path.join(out_dir, 'daily_employer_dynamics.csv'), index=False, encoding='utf-8-sig')
    
    # Сравнение работодателей
    emp_stats = df[df['employer'].isin(top_employers)].groupby('employer').agg(
        n=('employer', 'size'),
        median_salary=('salary_mid', 'median'),
        share_llm=('llm_flag', 'mean'),
        share_remote=('mentions_remote', 'mean'),
        mean_quality=('quality_score', 'mean')
    ).reset_index().sort_values('n', ascending=False).head(10)
    
    fig_dir = os.path.join(out_dir, '..', 'figures')
    ensure_dir(fig_dir)
    
    fig, axes = plt.subplots(1, 2, figsize=(15, 7))
    
    axes[0].barh(range(len(emp_stats)), emp_stats['median_salary'], color='#e74c3c', edgecolor='black')
    axes[0].set_yticks(range(len(emp_stats)))
    axes[0].set_yticklabels(emp_stats['employer'], fontsize=9)
    axes[0].set_xlabel('Медианная зарплата, ₽')
    axes[0].set_title('Зарплаты у топ-работодателей')
    axes[0].invert_yaxis()
    
    axes[1].barh(range(len(emp_stats)), emp_stats['mean_quality'], color='#3498db', edgecolor='black')
    axes[1].set_yticks(range(len(emp_stats)))
    axes[1].set_yticklabels(emp_stats['employer'], fontsize=9)
    axes[1].set_xlabel('Quality score')
    axes[1].set_title('Качество вакансий')
    axes[1].invert_yaxis()
    
    plt.tight_layout()
    plt.savefig(os.path.join(fig_dir, 'employer_comparison.png'), dpi=200)
    plt.close()
    
    return daily_emp, emp_stats


# ---------------------------
# Прогноз (10)
# ---------------------------

def simple_forecast(daily_df, out_dir):
    """
    Простая линейная экстраполяция тренда
    С явным указанием ограничений
    """
    # ПРОВЕРКА НА ПУСТЫЕ ДАННЫЕ
    if daily_df is None or len(daily_df) < 7:
        print("⚠️  Недостаточно данных для прогноза (нужно >= 7 дней)")
        return None
    
    from scipy import stats
    
    x = np.arange(len(daily_df))
    y = daily_df['vacancies'].values
    
    slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
    
    # Прогноз на 7 дней вперёд
    future_x = np.arange(len(daily_df), len(daily_df) + 7)
    future_y = slope * future_x + intercept
    
    fig_dir = os.path.join(out_dir, '..', 'figures')
    ensure_dir(fig_dir)
    
    plt.figure(figsize=(12, 6))
    plt.plot(x, y, 'o-', label='Фактические данные', linewidth=2, markersize=6)
    plt.plot(future_x, future_y, 'o--', label='Простая экстраполяция', color='red', linewidth=2)
    plt.axvline(x=len(daily_df)-0.5, color='gray', linestyle='--', alpha=0.5, label='Граница данных')
    plt.title('Качественный прогноз (линейная экстраполяция)\n⚠️ Ограничено недостаточной длиной временного ряда')
    plt.xlabel('День')
    plt.ylabel('Количество вакансий')
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(fig_dir, 'simple_forecast.png'), dpi=200)
    plt.close()
    
    forecast_info = {
        'slope': float(slope),
        'r_squared': float(r_value**2),
        'p_value': float(p_value),
        'trend': 'рост' if slope > 0 else 'снижение'
    }
    
    return forecast_info



# ---------------------------
# Geo
# ---------------------------

def load_world_cities_csv(path: str):
    if not path or not os.path.exists(path):
        return None
    df = safe_read_csv(path)
    cols = [c.lower() for c in df.columns]
    required = {"city", "lat", "lon"}
    if not required.issubset(set(cols)):
        return None
    df2 = df.copy()
    df2.columns = [c.lower() for c in df2.columns]
    df2["city_norm"] = df2["city"].astype(str).str.strip().str.lower()
    return df2

def geocode_cities(cities, cfg):
    ensure_dir("cache")
    cache_path = cfg["geo"]["geocode_cache_csv"]
    ensure_dir(os.path.dirname(cache_path))

    cache = {}
    if os.path.exists(cache_path):
        cdf = safe_read_csv(cache_path)
        for _, r in cdf.iterrows():
            cache[str(r["city"]).strip().lower()] = (float(r["lat"]), float(r["lon"]))

    world_cities = load_world_cities_csv(cfg["geo"].get("world_cities_csv"))
    geolocator = Nominatim(user_agent=cfg["geo"].get("geocode_user_agent", "ai-jobs"))
    rate = float(cfg["geo"].get("geocode_rate_limit_sec", 1.0))

    out_rows = []
    for city in tqdm(sorted(set([str(x) for x in cities if is_nonempty_str(str(x))])), desc="Geocoding cities"):
        key = city.strip().lower()
        if key in cache:
            lat, lon = cache[key]
            out_rows.append((city, lat, lon, "cache"))
            continue

        if world_cities is not None:
            hit = world_cities[world_cities["city_norm"] == key]
            if len(hit) > 0:
                lat = float(hit.iloc[0]["lat"])
                lon = float(hit.iloc[0]["lon"])
                cache[key] = (lat, lon)
                out_rows.append((city, lat, lon, "world_cities_csv"))
                continue

        lat = lon = None
        try:
            loc = geolocator.geocode(f"{city}, Россия", exactly_one=True, timeout=10)
            if loc:
                lat, lon = float(loc.latitude), float(loc.longitude)
        except Exception:
            lat = lon = None

        if lat and lon:
            cache[key] = (lat, lon)
            out_rows.append((city, lat, lon, "nominatim"))
        else:
            out_rows.append((city, np.nan, np.nan, "failed"))

        sleep(rate)

    cdf_out = pd.DataFrame(out_rows, columns=["city", "lat", "lon", "source"])
    cdf_out.to_csv(cache_path, index=False, encoding="utf-8-sig")
    return cdf_out

def build_world_map(city_counts_df, geo_df, out_html):
    df = city_counts_df.merge(geo_df[["city", "lat", "lon"]], on="city", how="left")
    df = df.dropna(subset=["lat", "lon"]).copy()

    if len(df) == 0:
        return False

    center_lat = float(df["lat"].mean())
    center_lon = float(df["lon"].mean())

    m = folium.Map(location=[center_lat, center_lon], zoom_start=4, tiles="cartodbpositron")
    mc = MarkerCluster().add_to(m)

    max_n = df["n"].max()
    for _, r in df.iterrows():
        n = int(r["n"])
        radius = 5 + 30 * math.sqrt(n / max_n)
        popup = folium.Popup(f"<b>{r['city']}</b><br>Вакансий: {n}", max_width=300)
        folium.CircleMarker(
            location=[float(r["lat"]), float(r["lon"])],
            radius=radius,
            color="#e74c3c",
            fill=True,
            fill_opacity=0.6,
            popup=popup
        ).add_to(mc)

    ensure_dir(os.path.dirname(out_html))
    m.save(out_html)
    return True


# ---------------------------
# City clustering
# ---------------------------

def city_feature_table(df: pd.DataFrame):
    g = df.groupby("city").agg(
        n=("city", "size"),
        share_salary=("salary_mid", lambda x: float(x.notna().mean())),
        median_salary=("salary_mid", "median"),
        mean_quality=("quality_score", "mean"),
        share_remote=("mentions_remote", "mean"),
        share_hybrid=("mentions_hybrid", "mean"),
        share_llm=("llm_flag", "mean"),
        mean_desc_len=("desc_len", "mean"),
        mean_skills=("skills_count", "mean"),
        redflag_test=("mentions_test_task", "mean"),
        redflag_overtime=("mentions_overtime", "mean"),
    ).reset_index()

    exp = df.pivot_table(index="city", columns="exp_bucket", values="employer", aggfunc="count", fill_value=0).reset_index()
    for c in ["junior", "middle", "senior", "unknown"]:
        if c not in exp.columns:
            exp[c] = 0
    exp["exp_total"] = exp[["junior", "middle", "senior", "unknown"]].sum(axis=1).replace(0, np.nan)
    for c in ["junior", "middle", "senior", "unknown"]:
        exp[f"share_{c}"] = exp[c] / exp["exp_total"]

    city_agg = g.merge(exp[["city", "share_junior", "share_middle", "share_senior", "share_unknown"]], on="city", how="left")
    return city_agg

def cluster_cities(city_df: pd.DataFrame, cfg, out_dir: str):
    min_vac = cfg["filters"]["min_city_vacancies"]
    city_df = city_df[city_df["n"] >= min_vac].copy()
    
    if len(city_df) < 3:
        print(f"⚠️  Недостаточно городов для кластеризации (< 3 после фильтра >= {min_vac} вакансий)")
        return city_df, {}

    feat_cols = [
        "n", "share_salary", "median_salary", "mean_quality", "share_remote", "share_hybrid",
        "share_llm", "mean_desc_len", "mean_skills", "redflag_test", "redflag_overtime",
        "share_junior", "share_middle", "share_senior"
    ]
    
    feat_names_ru = {
        "n": "количество вакансий",
        "share_salary": "доля с зарплатой",
        "median_salary": "медианная зарплата",
        "mean_quality": "качество",
        "share_remote": "доля remote",
        "share_hybrid": "доля hybrid",
        "share_llm": "доля LLM",
        "mean_desc_len": "длина описаний",
        "mean_skills": "кол-во навыков",
        "redflag_test": "доля с тест. зад.",
        "redflag_overtime": "доля с перераб.",
        "share_junior": "доля junior",
        "share_middle": "доля middle",
        "share_senior": "доля senior"
    }
    
    X = city_df[feat_cols].copy()
    X = X.replace([np.inf, -np.inf], np.nan).fillna(X.median(numeric_only=True))

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)

    best_k = None
    best_s = -1
    k_max = min(10, len(city_df) - 1)

    if k_max >= 2:
        for k in range(2, k_max + 1):
            km = KMeans(n_clusters=k, random_state=42, n_init=10)
            labels = km.fit_predict(Xs)
            s = silhouette_score(Xs, labels)
            if s > best_s:
                best_s = s
                best_k = k

    if best_k is None:
        city_df["cluster"] = 0
        return city_df, {"best_k": 1, "silhouette": None}

    km = KMeans(n_clusters=best_k, random_state=42, n_init=20)
    labels = km.fit_predict(Xs)
    city_df = city_df.copy()
    city_df["cluster"] = labels

    pca = PCA(n_components=2, random_state=42)
    XY = pca.fit_transform(Xs)
    city_df["pca1"] = XY[:, 0]
    city_df["pca2"] = XY[:, 1]
    
    var1, var2 = pca.explained_variance_ratio_[0] * 100, pca.explained_variance_ratio_[1] * 100
    
    # Автоинтерпретация осей
    loadings = pca.components_
    loadings_pc1 = loadings[0, :]
    top_idx_pc1 = np.argsort(np.abs(loadings_pc1))[-3:][::-1]
    top_feats_pc1 = [(feat_cols[i], loadings_pc1[i], feat_names_ru[feat_cols[i]]) for i in top_idx_pc1]
    
    loadings_pc2 = loadings[1, :]
    top_idx_pc2 = np.argsort(np.abs(loadings_pc2))[-3:][::-1]
    top_feats_pc2 = [(feat_cols[i], loadings_pc2[i], feat_names_ru[feat_cols[i]]) for i in top_idx_pc2]
    
    def describe_axis(top_feats):
        parts = []
        for feat, weight, name_ru in top_feats:
            sign = "↑" if weight > 0 else "↓"
            parts.append(f"{sign}{name_ru}")
        return ", ".join(parts)
    
    pc1_desc = describe_axis(top_feats_pc1)
    pc2_desc = describe_axis(top_feats_pc2)

    ensure_dir(out_dir)
    city_df.to_csv(os.path.join(out_dir, "city_clusters.csv"), index=False, encoding="utf-8-sig")

    fig_dir = os.path.join(out_dir, "..", "figures")
    ensure_dir(fig_dir)

    plt.figure(figsize=(13, 9))
    sns.scatterplot(data=city_df, x="pca1", y="pca2", hue="cluster", size="n", 
                    sizes=(50, 500), palette="Set2", edgecolor="black", linewidth=1.2, alpha=0.8)
    
    top_cities = city_df.nlargest(8, "n")
    for _, r in top_cities.iterrows():
        plt.text(r["pca1"] + 0.08, r["pca2"], r["city"], fontsize=9, weight="bold")
    
    plt.title(f"Кластеры городов (метод главных компонент), k={best_k}, silhouette={best_s:.3f}", 
              fontsize=14, fontweight="bold", pad=15)
    
    plt.xlabel(f"ГК1 ({var1:.1f}%): {pc1_desc}", fontsize=10, fontweight="bold")
    plt.ylabel(f"ГК2 ({var2:.1f}%): {pc2_desc}", fontsize=10, fontweight="bold")
    
    info_text = (
        f"Признаки кластеризации:\n"
        f"• Кол-во вакансий\n"
        f"• Медианная зарплата\n"
        f"• Доля remote/hybrid\n"
        f"• Доля LLM-навыков\n"
        f"• Качество вакансий\n"
        f"• Распределение опыта"
    )
    plt.text(0.02, 0.02, info_text,
             transform=plt.gca().transAxes,
             fontsize=8,
             verticalalignment='bottom',
             bbox=dict(boxstyle='round,pad=0.6', 
                      facecolor='#ecf0f1', 
                      edgecolor='#34495e',
                      linewidth=1.5,
                      alpha=0.92))
    
    plt.legend(title="Кластер", bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=9)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(fig_dir, "city_clusters_pca.png"), dpi=250)
    plt.close()

    prof = city_df.groupby("cluster").agg(
        cities=("city", lambda x: ", ".join(list(x)[:15])),
        n_cities=("city", "size"),
        total_vacancies=("n", "sum"),
        median_salary=("median_salary", "median"),
        mean_quality=("mean_quality", "mean"),
        share_remote=("share_remote", "mean"),
        share_llm=("share_llm", "mean"),
    ).reset_index().sort_values("total_vacancies", ascending=False)

    prof.to_csv(os.path.join(out_dir, "city_cluster_profiles.csv"), index=False, encoding="utf-8-sig")
    
    loadings_info = {
        "pc1_top": top_feats_pc1,
        "pc2_top": top_feats_pc2,
        "pc1_desc": pc1_desc,
        "pc2_desc": pc2_desc
    }

    return city_df, {
        "best_k": int(best_k), 
        "silhouette": float(best_s), 
        "var1": float(var1), 
        "var2": float(var2),
        "loadings": loadings_info
    }


# ---------------------------
# NLP
# ---------------------------

def text_analytics(df: pd.DataFrame, cfg, out_dir: str):
    min_len = cfg["nlp"]["min_text_length"]
    n_topics = cfg["nlp"]["n_topics"]
    top_per_topic = cfg["nlp"]["top_terms_per_topic"]

    texts = df["text_clean"].fillna("").astype(str)
    mask = texts.str.len() >= min_len
    texts2 = texts[mask]
    
    if len(texts2) == 0:
        print("⚠️  Нет текстов для NLP")
        return None

    def tokenizer(s):
        toks = s.split()
        toks = [t for t in toks if len(t) >= 3 and t not in RU_STOP and not t.isdigit()]
        return toks

    cv = CountVectorizer(tokenizer=tokenizer, min_df=5, max_df=0.7, ngram_range=(1, 2))
    X = cv.fit_transform(texts2)
    vocab = np.array(cv.get_feature_names_out())
    freqs = np.asarray(X.sum(axis=0)).ravel()
    top_idx = np.argsort(-freqs)[:cfg["filters"]["top_n_skills"]]
    top_terms = pd.DataFrame({"term": vocab[top_idx], "count": freqs[top_idx]})
    
    ensure_dir(out_dir)
    top_terms.to_csv(os.path.join(out_dir, "top_terms.csv"), index=False, encoding="utf-8-sig")

    tfidf = TfidfVectorizer(tokenizer=tokenizer, min_df=5, max_df=0.7, ngram_range=(1, 2))
    Xtf = tfidf.fit_transform(texts2)
    vocab2 = np.array(tfidf.get_feature_names_out())

    try:
        nmf = NMF(n_components=n_topics, random_state=42, init="nndsvd", max_iter=400)
        W = nmf.fit_transform(Xtf)
        H = nmf.components_
        topic_rows = []
        for k in range(n_topics):
            idx = np.argsort(-H[k])[:top_per_topic]
            topic_rows.append({"topic": k, "top_terms": ", ".join(vocab2[idx])})
        topics = pd.DataFrame(topic_rows)
        topics.to_csv(os.path.join(out_dir, "topics_nmf.csv"), index=False, encoding="utf-8-sig")
    except Exception:
        topics = None

    prag_cols = [c for c in df.columns if c.startswith("mentions_")]
    prag = df[prag_cols].mean().to_frame(name="share").reset_index().rename(columns={"index": "indicator"})
    prag.to_csv(os.path.join(out_dir, "pragmatics_aggregate.csv"), index=False, encoding="utf-8-sig")

    fig_dir = os.path.join(out_dir, "..", "figures")
    ensure_dir(fig_dir)
    top20 = top_terms.head(20)
    plt.figure(figsize=(10, 8))
    plt.barh(range(len(top20)), top20["count"], color="#9b59b6", edgecolor="black")
    plt.yticks(range(len(top20)), top20["term"])
    plt.xlabel("Частота")
    plt.title("Топ-20 терминов в описаниях вакансий")
    plt.gca().invert_yaxis()
    plt.tight_layout()
    plt.savefig(os.path.join(fig_dir, "top_terms.png"), dpi=200)
    plt.close()

    return {"top_terms": top_terms, "topics": topics, "prag": prag}


# ---------------------------
# Summary stats
# ---------------------------

def summary_stats(df: pd.DataFrame, out_dir: str):
    stats = {
        "total_vacancies": len(df),
        "unique_cities": df["city"].nunique(),
        "unique_employers": df["employer"].nunique(),
        "share_with_salary": float(df["salary_mid"].notna().mean()),
        "median_salary": float(df["salary_mid"].median()) if df["salary_mid"].notna().any() else np.nan,
        "mean_salary": float(df["salary_mid"].mean()) if df["salary_mid"].notna().any() else np.nan,
        "mean_quality_score": float(df["quality_score"].mean()),
        "share_remote": float(df["mentions_remote"].mean()),
        "share_hybrid": float(df["mentions_hybrid"].mean()),
        "share_llm": float(df["llm_flag"].mean()),
        "mean_skills_per_vacancy": float(df["skills_count"].mean()),
    }
    
    stats_df = pd.DataFrame([stats]).T.reset_index()
    stats_df.columns = ["metric", "value"]
    
    ensure_dir(out_dir)
    stats_df.to_csv(os.path.join(out_dir, "summary_stats.csv"), index=False, encoding="utf-8-sig")
    
    exp_dist = df["exp_bucket"].value_counts().sort_index()
    if len(exp_dist) > 0:
        fig_dir = os.path.join(out_dir, "..", "figures")
        ensure_dir(fig_dir)
        
        plt.figure(figsize=(10, 6))
        exp_dist.plot(kind="bar", color="#f39c12", edgecolor="black")
        plt.ylabel("Количество вакансий")
        plt.title("Распределение по опыту работы")
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.savefig(os.path.join(fig_dir, "experience_distribution.png"), dpi=200)
        plt.close()
    
    return stats


# ---------------------------
# Report HTML
# ---------------------------

def render_report(df, cfg, stats, artifacts, forecast_info, out_html):
    from jinja2 import Template
    
    ensure_dir(os.path.dirname(out_html))
    
    # Читаем шаблон из файла
    template_path = cfg.get("output", {}).get("html_template", "template.html")
    
    if not os.path.exists(template_path):
        print(f"⚠️  Шаблон не найден: {template_path}, используем minimal")
        # Минимальный fallback-шаблон
        tpl = Template("""
            <!doctype html>
            <html lang="ru">
            <head><meta charset="utf-8"><title>Отчёт</title></head>
            <body>
            <h1>Анализ вакансий</h1>
            <p>Сгенерировано: {{ generated }}</p>
            <p>Всего вакансий: {{ stats.total_vacancies }}</p>
            <p>⚠️ HTML-шаблон не найден: {{ template_path }}</p>
            </body>
            </html>
        """)
    else:
        with open(template_path, "r", encoding="utf-8") as f:
            template_content = f.read()
        tpl = Template(template_content)
    
    html = tpl.render(
        generated=datetime.now().strftime("%d.%m.%Y %H:%M"),
        stats=stats,
        artifacts=artifacts,
        forecast_info=forecast_info
    )
    
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)



# ---------------------------
# Packaging
# ---------------------------

def build_zip(cfg, zip_path):
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        def add_path(p):
            if os.path.isdir(p):
                for root, _, files in os.walk(p):
                    for fn in files:
                        full = os.path.join(root, fn)
                        z.write(full, os.path.relpath(full, "."))
            elif os.path.exists(p):
                z.write(p, os.path.relpath(p, "."))

        add_path("data")
        add_path("results")
        add_path("extended_pipeline.py")
        add_path("config.yaml")
        add_path("requirements.txt")
        add_path("Makefile")


# ---------------------------
# Main
# ---------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--package", action="store_true")
    args = ap.parse_args()

    with open(args.config, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    results_dir = cfg["output"]["results_dir"]
    for subdir in ["figures", "tables", "maps", "nlp"]:
        ensure_dir(os.path.join(results_dir, subdir))

    print("\n🚀 Загрузка данных...")
    df = load_dataset(cfg)
    df = filter_excluded_cities(df, cfg)
    df = compute_quality(df)
    df.to_csv(os.path.join(results_dir, "tables", "dataset_normalized.csv"), index=False, encoding="utf-8-sig")
    print(f"✅ Загружено {len(df)} вакансий")

    print("\n📊 Общая статистика...")
    stats = summary_stats(df, os.path.join(results_dir, "tables"))

    print("\n📈 Динамика внутри периода...")
    daily = daily_dynamics(df, os.path.join(results_dir, "tables"))

    print("\n🗺️  Геокодирование и карта...")
    city_counts = df.groupby("city").size().reset_index(name="n").sort_values("n", ascending=False)
    geo_df = geocode_cities(city_counts["city"].tolist(), cfg)
    ok_map = build_world_map(city_counts, geo_df, os.path.join(results_dir, "maps", "world_map.html"))

    print("\n🌆 Географический разрез...")
    city_daily, city_stats = city_dynamics(df, cfg, os.path.join(results_dir, "tables"))

    print("\n🔬 Кластеризация городов...")
    city_df = city_feature_table(df)
    city_df.to_csv(os.path.join(results_dir, "tables", "city_features.csv"), index=False, encoding="utf-8-sig")
    clustered, cl_info = cluster_cities(city_df, cfg, os.path.join(results_dir, "tables"))

    print("\n🏢 Корпоративный разрез...")
    rank = employer_ranking(df, cfg, os.path.join(results_dir, "tables"))
    emp_daily, emp_stats = employer_dynamics(df, cfg, os.path.join(results_dir, "tables"))

    print("\n🔮 Прогноз...")
    forecast_info = None
    if daily is not None:
        forecast_info = simple_forecast(daily, os.path.join(results_dir, "tables"))
    else:
        print("⚠️  Пропуск прогноза (нет данных по дням)")


    print("\n📝 NLP анализ...")
    nlp_res = text_analytics(df, cfg, os.path.join(results_dir, "nlp"))

    artifacts = {
        "daily_vac": os.path.exists(os.path.join(results_dir, "figures", "daily_vacancies.png")),
        "daily_quality": os.path.exists(os.path.join(results_dir, "figures", "daily_quality.png")),
        "daily_llm": os.path.exists(os.path.join(results_dir, "figures", "daily_llm.png")),
        "city_comparison": os.path.exists(os.path.join(results_dir, "figures", "city_comparison.png")),
        "city_cluster_plot": os.path.exists(os.path.join(results_dir, "figures", "city_clusters_pca.png")),
        "employers_plot": os.path.exists(os.path.join(results_dir, "figures", "top_employers.png")),
        "employer_comparison": os.path.exists(os.path.join(results_dir, "figures", "employer_comparison.png")),
        "forecast": os.path.exists(os.path.join(results_dir, "figures", "simple_forecast.png")),
        "top_terms_plot": os.path.exists(os.path.join(results_dir, "figures", "top_terms.png")),
        "exp_plot": os.path.exists(os.path.join(results_dir, "figures", "experience_distribution.png")),
        "map_ok": ok_map
    }


    print("\n📄 Генерация отчёта...")
    render_report(df, cfg, stats, artifacts, forecast_info, os.path.join(results_dir, "report.html"))

    print("\n✅ ГОТОВО!")
    print(f"  • Отчёт:   {os.path.join(results_dir, 'report.html')}")
    print(f"  • Карта:   {os.path.join(results_dir, 'maps', 'world_map.html')}")
    print(f"  • Таблицы: {os.path.join(results_dir, 'tables')}")
    print(f"  • Графики: {os.path.join(results_dir, 'figures')}")

    if args.package:
        zip_name = f"{cfg['output']['package_name']}_{now_str()}.zip"
        build_zip(cfg, zip_name)
        print(f"\n📦 Архив: {zip_name}")

if __name__ == "__main__":
    main()
