#!/usr/bin/env python3
"""Скрипт для проверки Yandex токена."""

import sys
import httpx
import json


def test_iam_exchange(oauth_token: str) -> dict:
    """Обменять OAuth на IAM."""
    print(f"Проверка OAuth токена: {oauth_token[:10]}...")
    
    response = httpx.post(
        "https://iam.api.cloud.yandex.net/iam/v1/tokens",
        json={"yandexPassportOauthToken": oauth_token},
        timeout=30.0
    )
    
    response.raise_for_status()
    return response.json()


def test_models(iam_token: str, folder_id: str = None):
    """Проверить доступные модели."""
    print(f"\nПроверка доступа к моделям (folder_id={folder_id})...")
    
    headers = {"Authorization": f"Bearer {iam_token}"}
    
    # Пробуем chatCompletion
    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/chatCompletion"
    
    model_uri = f"gpt://{folder_id}/yandexgpt-lite" if folder_id else "yandexgpt-lite"
    
    payload = {
        "modelUri": model_uri,
        "completionOptions": {
            "stream": False,
            "temperature": 0.3,
            "maxTokens": "100",
        },
        "messages": [
            {"role": "user", "text": "Привет"}
        ]
    }
    
    if folder_id:
        headers["x-folder-id"] = folder_id
    
    try:
        response = httpx.post(url, headers=headers, json=payload, timeout=30.0)
        response.raise_for_status()
        
        result = response.json()
        print("✓ chatCompletion API работает!")
        print(f"Ответ: {result['result']['alternatives'][0]['message']['text'][:100]}")
        return True
        
    except httpx.HTTPStatusError as e:
        print(f"✗ chatCompletion API ошибка: {e.response.status_code}")
        print(f"Ответ: {e.response.text[:500]}")
        
        # Пробуем старый completion
        print("\nПробую legacy completion API...")
        url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
        
        payload = {
            "modelUri": model_uri,
            "prompt": {
                "text": "Привет",
                "options": {"maxTokens": 100, "temperature": 0.3}
            }
        }
        
        try:
            response = httpx.post(url, headers=headers, json=payload, timeout=30.0)
            response.raise_for_status()
            print("✓ Legacy completion API работает!")
            return True
        except httpx.HTTPStatusError as e2:
            print(f"✗ Legacy API тоже ошибка: {e2.response.status_code}")
            print(f"Ответ: {e2.response.text[:500]}")
            return False


def main():
    print("="*60)
    print("YandexGPT API Tester")
    print("="*60)
    
    # Запрашиваем данные
    import os
    oauth = input("OAuth токен (или из переменной YANDEX_OAUTH): ").strip()
    if not oauth:
        oauth = os.environ.get("YANDEX_OAUTH")
    
    if not oauth:
        print("Необходим OAuth токен!")
        print("Получите: https://oauth.yandex.ru/authorize?response_type=token&client_id=1c08aeebf34d47b39448267a50d3d28e")
        sys.exit(1)
    
    folder_id = input("Folder ID (опционально): ").strip()
    
    # Проверяем IAM
    try:
        iam_result = test_iam_exchange(oauth)
        iam_token = iam_result["iamToken"]
        expires = iam_result.get("expiresAt", "?")
        print(f"✓ IAM токен получен")
        print(f"  Истекает: {expires}")
        print(f"  Токен: {iam_token[:20]}...")
    except Exception as e:
        print(f"✗ Ошибка получения IAM: {e}")
        print(f"  Ответ: {getattr(e, 'response', {}).text if hasattr(e, 'response') else 'N/A'}")
        sys.exit(1)
    
    # Проверяем модели
    if test_models(iam_token, folder_id):
        print("\n" + "="*60)
        print("✓ Всё работает! Можно использовать в RusAdmin.")
        print("="*60)
        print(f"\nКонфиг для ~/.config/rusadmin/config.yaml:")
        print(f"provider: yandexgpt")
        print(f"api_key: {oauth}")
        if folder_id:
            print(f"folder_id: {folder_id}")
        print(f"model: yandexgpt-lite")
    else:
        print("\n" + "="*60)
        print("✗ Проблемы с доступом к моделям")
        print("="*60)
        print("\nПроверьте:")
        print("1. Folder ID — должен быть из вашего облака")
        print("2. Права в IAM — нужна роль ai.languageModels.user")
        print("3. Баланс — в облаке должны быть средства")
        sys.exit(1)


if __name__ == "__main__":
    main()
