# Shenxiu Music UI 数据库设计

## 1. 核心实体及 E-R 关系图

```mermaid
erDiagram
    USER {
        uuid id PK
        string username
        string password
        string email
        string avatar
        datetime created_at
        datetime updated_at
    }

    ARTIST {
        uuid id PK
        string name
        string avatar
        string description
        datetime created_at
        datetime updated_at
    }

    ALBUM {
        uuid id PK
        uuid artist_id FK
        string title
        string cover_image
        date release_date
        datetime created_at
        datetime updated_at
    }

    SONG {
        uuid id PK
        uuid album_id FK
        string title
        int duration "秒"
        string file_url
        datetime created_at
        datetime updated_at
    }

    PLAYLIST {
        uuid id PK
        uuid user_id FK
        string name
        string description
        string cover_image
        datetime created_at
        datetime updated_at
    }

    SONG_ARTIST {
        uuid song_id PK,FK
        uuid artist_id PK,FK
    }

    PLAYLIST_SONG {
        uuid playlist_id PK,FK
        uuid song_id PK,FK
        int sort_order
    }

    USER_LIKE_SONG {
        uuid user_id PK,FK
        uuid song_id PK,FK
        datetime liked_at
    }

    USER ||--o{ PLAYLIST : creates
    USER ||--o{ USER_LIKE_SONG : likes
    SONG ||--o{ USER_LIKE_SONG : liked_by
    ARTIST ||--o{ ALBUM : owns
    ALBUM ||--o{ SONG : contains
    SONG ||--o{ SONG_ARTIST : performed_by
    ARTIST ||--o{ SONG_ARTIST : performs
    PLAYLIST ||--o{ PLAYLIST_SONG : contains
    SONG ||--o{ PLAYLIST_SONG : belongs_to
```

## 2. 核心数据表结构 (Django Models)

### User / 用户表

- **id** (UUID): 主键
- **username** (String): 用户名
- **email** (String): 邮箱
- **password** (String): 密码哈希
- **avatar** (String): 头像 URL
- _(继承 `AbstractUser`)_

### Artist / 歌手表

- **id** (UUID): 主键
- **name** (String): 歌手名称
- **avatar** (String): 歌手照片
- **description** (Text): 歌手简介

### Album / 专辑表

- **id** (UUID): 主键
- **title** (String): 专辑名称
- **artist** (ForeignKey): 关联 `Artist`
- **cover_image** (String): 专辑封面
- **release_date** (Date): 发行日期

### Song / 歌曲表

- **id** (UUID): 主键
- **title** (String): 歌曲名称
- **album** (ForeignKey): 关联 `Album`
- **artists** (ManyToManyField): 多对多关联 `Artist`，一首歌可能有多个歌手
- **duration** (Integer): 时长(秒)
- **file_url** (FileField): 音频文件（上传时以 `id` 命名绑定，便于后续 MP3 分析）

### Playlist / 歌单表

- **id** (UUID): 主键
- **name** (String): 歌单名称
- **user** (ForeignKey): 关联创建者的 `User`
- **description** (Text): 歌单简介
- **cover_image** (String): 封面图片

### PlaylistSong / 歌单-歌曲关联表

- **playlist** (ForeignKey): 关联 `Playlist`
- **song** (ForeignKey): 关联 `Song`
- **sort_order** (Integer): 歌曲在歌单中的排序位置

### UserLikeSong / 用户喜欢歌曲记录表

- **user** (ForeignKey): 关联 `User`
- **song** (ForeignKey): 关联 `Song`
- **liked_at** (DateTime): 收藏时间
