import streamlit as st
import re
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound
from google import genai
from google.genai import types

# 페이지 설정
st.set_page_config(page_title="SubFix AI - 무료 유튜브 자막 교정기", page_icon="📝", layout="centered")

st.title("📝 SubFix AI: 유튜브 자막 오타 교정 & 다운로드")
st.markdown("유튜브 링크를 넣으면 **무료 Gemini AI**가 오타와 전문 용어를 매끄럽게 고쳐주는 웹앱입니다.")

# 사이드바 설정 (Gemini API 키 입력)
with st.sidebar:
    st.header("⚙️ 설정(밑에꺼 복사 붙여넣기)")
    # 수정 완료: 라벨은 안내 문구로 수정하고, 실제 키는 placeholder나 입력값으로 받도록 정리
    api_key_input = st.text_input(
        "AIzaSyCkT08UL2rlruGGGGAj6IfU7NwZfVn679w", 
        type="password", 
        placeholder="AIza...",
        help="Google AI Studio(aistudio.google.com)에서 무료로 발급받은 키를 입력하세요."
    )
    st.markdown("---")
    st.markdown("💡 **발급 방법:** [Google AI Studio](https://aistudio.google.com/) 접속 → `Get API key` 클릭 (카드 등록 불필요)")

# 유튜브 영상 ID 추출 함수
def extract_video_id(url: str) -> str:
    patterns = [
        r'(?:v=|\/)([0-9A-Za-z_-]{11}).*',
        r'(?:embed\/)([0-9A-Za-z_-]{11})',
        r'(?:youtu\.be\/)([0-9A-Za-z_-]{11})'
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None

# 자막을 SRT 형식 문자열로 변환하는 함수
def convert_to_srt(transcript_data):
    srt_output = ""
    for idx, item in enumerate(transcript_data, start=1):
        start_sec = item['start']
        end_sec = start_sec + item.get('duration', 3.0)
        
        def format_time(sec):
            hours = int(sec // 3600)
            minutes = int((sec % 3600) // 60)
            seconds = int(sec % 60)
            milliseconds = int((sec - int(sec)) * 1000)
            return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"
        
        srt_output += f"{idx}\n{format_time(start_sec)} --> {format_time(end_sec)}\n{item['text']}\n\n"
    return srt_output

# 메인 입력창
url = st.text_input("유튜브 영상 URL을 입력하세요", placeholder="https://www.youtube.com/watch?v=...")

if st.button("🚀 자막 가져오기", type="primary"):
    if not url:
        st.warning("유튜브 URL을 입력해주세요.")
    else:
        video_id = extract_video_id(url)
        if not video_id:
            st.error("유효하지 않은 유튜브 URL입니다.")
        else:
            with st.spinner("유튜브에서 자막을 추출하는 중..."):
                try:
                    # 안전하게 인스턴스 방식으로 자막 가져오기 (버전 호환성 문제 방지)
                    transcript_api = YouTubeTranscriptApi()
                    fetched_data = transcript_api.fetch(video_id, languages=['ko', 'en'])
                    
                    st.session_state['transcript'] = [
                        {
                            "id": i, 
                            "start": item.start, 
                            "duration": getattr(item, 'duration', 3.0), 
                            "text": item.text
                        }
                        for i, item in enumerate(fetched_data)
                    ]
                    st.session_state['video_id'] = video_id
                    st.success("자막을 성공적으로 불러왔습니다!")
                except TranscriptsDisabled:
                    st.error("이 영상은 자막 기능이 꺼져 있습니다.")
                except NoTranscriptFound:
                    st.error("사용 가능한 자막을 찾을 수 없습니다.")
                except Exception as e:
                    st.error(f"오류가 발생했습니다: {e}")

# 자막이 로드된 경우 화면 표시
if 'transcript' in st.session_state:
    st.markdown("---")
    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader("📺 유튜브 영상 미리보기")
        st.video(f"https://www.youtube.com/watch?v={st.session_state['video_id']}")
    
    with col2:
        st.subheader("✨ AI 자막 교정 (무료)")
        video_title = st.text_input("영상 주제/제목 (AI 문맥 파악용)", value="일반 강의/영상")
        
        if st.button("🤖 Gemini AI로 오타 일괄 교정"):
            if not api_key_input:
                st.error("좌측 사이드바에 Gemini API Key를 먼저 입력해주세요!")
            else:
                with st.spinner("Gemini AI가 자막 오타와 전문 용어를 교정하고 있습니다..."):
                    try:
                        client = genai.Client(api_key=api_key_input)
                        
                        texts_to_correct = "\n".join([f"[{item['id']}] {item['text']}" for item in st.session_state['transcript']])
                        
                        prompt = f"""
                        당신은 전문 자막 교정 에디터입니다. 아래는 유튜브 자동 생성 자막입니다.
                        영상 주제: "{video_title}"
                        
                        요청 사항:
                        1. 문맥상 잘못 인식된 고유명사, 전문 용어나 오타를 올바르게 수정하세요.
                        2. 의미를 왜곡하지 말고 자연스러운 문장으로 다듬어 주세요.
                        3. 결과는 반드시 원래 포맷인 `[ID] 수정된 텍스트` 형태로 정확히 매칭해서 출력해 주세요. 다른 설명이나 인사말은 절대 붙이지 마세요.
                        
                        원본 자막:
                        {texts_to_correct}
                        """
                        
                        response = client.models.generate_content(
                            model="gemini-3.8-flash",
                            contents=prompt,
                            config=types.GenerateContentConfig(temperature=0.3)
                        )
                        
                        corrected_raw = response.text
                        corrected_map = {}
                        for line in corrected_raw.split('\n'):
                            match = re.match(r'\[(\d+)\]\s*(.*)', line)
                            if match:
                                corrected_map[int(match.group(1))] = match.group(2)
                        
                        for item in st.session_state['transcript']:
                            if item['id'] in corrected_map:
                                item['text'] = corrected_map[item['id']]
                                
                        st.success("AI 교정이 완료되었습니다!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"AI 교정 중 오류 발생: {e}")

    st.markdown("---")
    st.subheader("📜 대본 및 자막 리스트 (직접 수정 가능)")
    
    for idx, item in enumerate(st.session_state['transcript']):
        c1, c2 = st.columns([1, 5])
        with c1:
            st.text(f"[{item['start']:.1f}초]")
        with c2:
            st.session_state['transcript'][idx]['text'] = st.text_input(
                label=f"자막 {idx}", 
                value=item['text'], 
                label_visibility="collapsed"
            )

    srt_data = convert_to_srt(st.session_state['transcript'])
    st.download_button(
        label="📥 교정된 자막 .srt 파일 다운로드",
        data=srt_data,
        file_name="corrected_subtitle.srt",
        mime="text/plain"
    )