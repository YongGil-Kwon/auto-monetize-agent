"""Meta(Instagram/Facebook) 연동에 필요한 '만료되지 않는' 토큰들을 한 번에 발급받는 도우미.

실행 전 준비물 (Meta for Developers에서 1회 설정):
  1. https://developers.facebook.com/apps 에서 앱 생성 (유형: 비즈니스)
  2. 앱에 "Instagram" 제품 추가
  3. 앱 roles에 본인 계정을 관리자(Admin)로 추가 → 앱을 '개발 모드'로 둔 채 운영하면
     App Review(심사) 없이 본인 계정으로는 바로 사용 가능
  4. Graph API Explorer(https://developers.facebook.com/tools/explorer/)에서
     - 내 앱 선택
     - User Token 생성, 권한: pages_show_list, pages_read_engagement,
       pages_manage_posts, instagram_basic, instagram_content_publish
     - "Generate Access Token" 으로 단기(1시간) 토큰 발급 후 복사

이 스크립트가 하는 일:
  단기 사용자 토큰 → 장기(60일) 사용자 토큰 교환
  → 장기 사용자 토큰으로 연결된 페이지 목록 + 페이지 액세스 토큰(비만료) 조회
  → 선택한 페이지에 연결된 Instagram 비즈니스 계정 ID 조회
  → .env에 바로 붙여넣을 수 있는 값들을 출력

참고: 페이지 액세스 토큰은 "장기 사용자 토큰"으로 발급받으면 만료되지 않지만,
그 토큰을 발급한 장기 사용자 토큰 자체가 무효화(비밀번호 변경, 앱 권한 해제 등)되면
페이지 토큰도 함께 무효화됩니다. 또한 이 토큰들은 비밀번호에 준하는 민감정보이니
절대 커밋/공유하지 마세요.
"""

import sys

import requests

GRAPH_API_VERSION = "v27.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"


def exchange_long_lived_user_token(app_id: str, app_secret: str, short_lived_token: str) -> str:
    resp = requests.get(
        f"{GRAPH_BASE}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": short_lived_token,
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def list_pages(long_lived_user_token: str) -> list:
    resp = requests.get(
        f"{GRAPH_BASE}/me/accounts",
        params={"access_token": long_lived_user_token, "fields": "id,name,access_token"},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("data", [])


def get_ig_business_account(page_id: str, page_access_token: str) -> str | None:
    resp = requests.get(
        f"{GRAPH_BASE}/{page_id}",
        params={"fields": "instagram_business_account", "access_token": page_access_token},
        timeout=15,
    )
    resp.raise_for_status()
    ig = resp.json().get("instagram_business_account")
    return ig["id"] if ig else None


def main() -> None:
    print("=== Meta(Instagram/Facebook) 비만료 토큰 발급 도우미 ===\n")
    app_id = input("App ID: ").strip()
    app_secret = input("App Secret: ").strip()
    short_lived_token = input("Graph API Explorer에서 복사한 단기 사용자 토큰: ").strip()

    if not (app_id and app_secret and short_lived_token):
        print("모든 값을 입력해야 합니다.", file=sys.stderr)
        sys.exit(1)

    print("\n[1/3] 장기 사용자 토큰으로 교환 중...")
    long_lived_user_token = exchange_long_lived_user_token(app_id, app_secret, short_lived_token)
    print("완료.")

    print("[2/3] 연결된 페이지 목록 조회 중...")
    pages = list_pages(long_lived_user_token)
    if not pages:
        print("연결된 페이지가 없습니다. Facebook 페이지를 먼저 만들고 권한을 다시 확인하세요.", file=sys.stderr)
        sys.exit(1)

    if len(pages) == 1:
        page = pages[0]
    else:
        print("\n연결된 페이지가 여러 개입니다. 사용할 페이지를 선택하세요:")
        for i, p in enumerate(pages):
            print(f"  [{i}] {p['name']} (id={p['id']})")
        choice = input("번호, 페이지 이름, 또는 페이지 ID 입력: ").strip()

        page = None
        if choice.isdigit() and int(choice) < len(pages):
            page = pages[int(choice)]
        else:
            for p in pages:
                if choice == p["id"] or choice.lower() == p["name"].lower():
                    page = p
                    break

        if page is None:
            print(f"'{choice}'와 일치하는 페이지를 찾지 못했습니다. 위 목록의 번호, 이름, id 중 하나를 입력하세요.", file=sys.stderr)
            sys.exit(1)

    page_id = page["id"]
    page_access_token = page["access_token"]  # 장기 사용자 토큰 기반이라 만료되지 않음

    print(f"[3/3] '{page['name']}' 페이지에 연결된 Instagram 비즈니스 계정 조회 중...")
    ig_user_id = get_ig_business_account(page_id, page_access_token)
    if not ig_user_id:
        print(
            "이 페이지에 연결된 Instagram 비즈니스 계정을 찾지 못했습니다.\n"
            "인스타그램 앱 > 설정 > 계정 > 프로페셔널 계정으로 전환 > 이 Facebook 페이지와 연결을 확인하세요.",
            file=sys.stderr,
        )
        sys.exit(1)

    print("\n" + "=" * 60)
    print("아래 값을 .env 파일에 붙여넣으세요 (페이지 토큰은 만료되지 않습니다):")
    print("=" * 60)
    print(f"IG_USER_ID={ig_user_id}")
    print(f"IG_ACCESS_TOKEN={page_access_token}")
    print(f"FB_PAGE_ID={page_id}")
    print(f"FB_PAGE_ACCESS_TOKEN={page_access_token}")
    print("=" * 60)


if __name__ == "__main__":
    main()
