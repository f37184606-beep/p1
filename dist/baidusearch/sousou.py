import requests
from bs4 import BeautifulSoup
import sys

# =================配置区域=================
# 建议：如果运行提示“安全验证”，请在浏览器重新抓包，替换这里的 COOKIE_STR
COOKIE_STR = "BAIDUID_BFESS=0F4124974A5EE6515E938166799DBC6E:FG=1; newlogin=1; ploganondeg=1; BDUSS=lPT1NuR2hzRGw2YzVPV212RzkzWVo5a1Vyd1JLUVVHRnB0TjFMRUhKNnBvb1JwSVFBQUFBJCQAAAAAAQAAAAEAAAAJjjNrAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAKkVXWmpFV1pU3; BDUSS_BFESS=lPT1NuR2hzRGw2YzVPV212RzkzWVo5a1Vyd1JLUVVHRnB0TjFMRUhKNnBvb1JwSVFBQUFBJCQAAAAAAQAAAAEAAAAJjjNrAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAKkVXWmpFV1pU3; BIDUPSID=0F4124974A5EE6515E938166799DBC6E; PSTM=1767836941; H_PS_PSSID=63143_66578_66590_66680_66690_66684_66806_66852_66998_67006_67050_67092_67054_67044_67108_67140_67149_67152_67161_67177_67212_67218_67228_67240_67231_67233_67244_67235_67274; BD_UPN=12314753; BA_HECTOR=a4008ka5848l8101a5058h2k2h25a11klu38f26; ZFY=sMeBdoL7QFmYn26Nn8DmR3Lc2SQxcvilrW77:AOZSQjw:C; BD_CK_SAM=1; PSINO=1; delPer=0; H_PS_645EC=ddc1mM38fv%2BU43Y3VcxTQ7Q4jzrOQNWINVIW1gAv64UPyssKUkvGJsvSD2AR2VCD%2B7E; channel=bing; baikeVisitId=5d1aee79-4d11-491d-be23-adbe515b8941; BDORZ=FFFB88E999055A3F8A630C64834BD6D0; H_WISE_SIDS=63143_66578_66590_66680_66690_66684_66806_66852_66998_67006_67050_67092_67054_67044_67108_67140_67149_67152_67161_67177_67212_67218_67228_67240_67231_67233_67244_67235_67274; BDRCVFR[I1GM4qgEDat]=mk3SLVN4HKm; BDSVRTM=48"
# =========================================

def get_headers():
    return {
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "accept-encoding": "gzip, deflate",
        "accept-language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
        "cache-control": "max-age=0",
        "connection": "keep-alive",
        "cookie": COOKIE_STR,
        "host": "www.baidu.com",
        "referer": "https://cn.bing.com/",
        "sec-ch-ua": '"Microsoft Edge";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "same-origin",
        "sec-fetch-user": "?1",
        "upgrade-insecure-requests": "1",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0"
    }

def sousou_app():
    print("=" * 30)
    print("      搜搜App (增强版)")
    print("=" * 30)

    try:
        keyword = input("请输入查询关键字: ").strip()
        if not keyword:
            print("错误：关键字不能为空！")
            return

        page_input = input("请输入页码 (默认1): ").strip()
        page = int(page_input) if page_input.isdigit() and int(page_input) > 0 else 1
    except KeyboardInterrupt:
        print("\n用户取消操作。")
        return

    # 分页逻辑
    pn = (page - 1) * 10
    url = "https://www.baidu.com/s"
    params = {"wd": keyword, "pn": pn}

    print(f"\n正在通过百度搜索 '{keyword}' (第{page}页)...\n")

    try:
        # 发送请求
        resp = requests.get(url, headers=get_headers(), params=params, timeout=10)
        resp.encoding = 'utf-8' # 强制编码

        # 状态码检查
        if resp.status_code != 200:
            print(f"请求失败，HTTP状态码: {resp.status_code}")
            return

        # 核心解析逻辑
        soup = BeautifulSoup(resp.text, 'html.parser')

        # 1. 检查是否触发了安全验证（反爬虫）
        if "安全验证" in soup.title.string if soup.title else "" or "wappass.baidu.com" in resp.url:
            print("【严重错误】触发了百度安全验证！")
            print("原因：Cookie已过期 或 IP请求频率过高。")
            print("解决：请在浏览器访问百度，重新抓包获取最新的 Cookie 填入代码中。")
            return

        # 2. 提取搜索结果容器
        # 修改点：使用更宽泛的 .c-container，能匹配到百科、视频、贴吧等多种卡片
        result_items = soup.select('.c-container')

        # 3. 过滤掉无效的容器（比如纯广告或推荐）
        valid_results = [item for item in result_items if item.get_text().strip()]

        if not valid_results:
            print("未找到相关结果。")
            # 调试信息：打印HTML前500个字符看看到底返回了什么
            print(f"Debug: 页面标题是 -> {soup.title.string if soup.title else '无标题'}")
            return

        # 4. 遍历并提取数据
        count = 0
        for item in valid_results:
            # --- 提取标题 ---
            # 优先找 h3 (标准结果)，其次找 .c-title (视频/特殊卡片)
            title_tag = item.find('h3')
            if not title_tag:
                title_tag = item.select_one('.c-title')
            
            # 如果连标题都没有，说明可能不是一条有效结果，跳过
            if not title_tag:
                continue

            title = title_tag.get_text().strip()
            
            # --- 提取摘要 ---
            # 尝试多种常见的摘要 class
            abstract_tag = item.select_one('.c-abstract, .content-right_8Zs40, .c-span18, .c-font-normal')
            abstract = abstract_tag.get_text().strip() if abstract_tag else "（该条目无详细摘要）"

            # --- 提取来源 ---
            # 尝试找底部来源链接条
            source_tag = item.select_one('.c-showurl, .c-source, .c-color-gray')
            source = source_tag.get_text().strip() if source_tag else "百度搜索"

            # --- 提取封面 ---
            # 查找容器内的图片
            img_tag = item.find('img')
            cover_url = "无"
            if img_tag:
                src = img_tag.get('src', '')
                # 简单过滤：必须是http开头，且不能是某些特定的透明像素图
                if src.startswith('http') and 'pixel' not in src:
                    cover_url = src

            # --- 打印输出 ---
            print("…" * 15)
            print(f"标题: {title}")
            print(f"摘要：{abstract}")
            print(f"来源: {source}")
            print(f"封面：{cover_url}")
            count += 1
        
        print("…" * 15)
        print(f"\n成功获取 {count} 条结果。")

    except requests.exceptions.RequestException as e:
        print(f"网络连接错误: {e}")
    except Exception as e:
        print(f"解析过程发生未知错误: {e}")

if __name__ == "__main__":
    sousou_app()