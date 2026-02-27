import json
from typing import Optional
import anthropic
from app.core.config import settings


class ClaudeClient:
    def __init__(self):
        self.client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = settings.CLAUDE_MODEL

    async def generate_recommendations(
        self,
        likes: list[dict],
        media_types: Optional[list[str]] = None,
        num_recommendations: int = 10,
    ) -> tuple[str, list[dict]]:
        """
        Generate personalized recommendations based on user's likes.

        Args:
            likes: List of user's liked media items with metadata
            media_types: Optional filter for specific media types
            num_recommendations: Number of recommendations to generate

        Returns:
            Tuple of (prompt used, list of recommendations)
        """
        # Format likes by media type
        likes_by_type = {}
        for like in likes:
            media_type = like.get("media_type", "unknown")
            if media_type not in likes_by_type:
                likes_by_type[media_type] = []
            likes_by_type[media_type].append(like)

        # Build the likes description
        likes_description = []
        for media_type, items in likes_by_type.items():
            if media_types and media_type not in media_types:
                continue

            type_label = media_type.replace("_", " ").title() + "s"
            likes_description.append(f"\n## {type_label} ({len(items)} items):")

            for item in items[:50]:  # Limit to avoid token limits
                title = item.get("title", "Unknown")
                metadata = item.get("metadata", {})

                details = [title]
                if metadata.get("year"):
                    details.append(f"({metadata['year']})")
                if metadata.get("artist"):
                    details.append(f"by {metadata['artist']}")
                if metadata.get("director"):
                    details.append(f"dir. {metadata['director']}")
                if metadata.get("genre"):
                    details.append(f"[{', '.join(metadata['genre'][:3])}]")

                likes_description.append(f"- {' '.join(details)}")

        likes_text = "\n".join(likes_description)

        # Determine what types to recommend
        types_to_recommend = media_types or list(likes_by_type.keys())
        types_text = ", ".join(t.replace("_", " ") for t in types_to_recommend)

        prompt = f"""You are a media recommendation expert with deep knowledge of movies, TV shows, music, books, and other media. Based on the user's liked items below, suggest {num_recommendations} new items they would enjoy.

For each recommendation:
1. Provide the title and basic info (year, artist/director where applicable)
2. Explain why they would like it based on specific patterns in their likes
3. Give a confidence score from 1-10

USER'S LIKED MEDIA:
{likes_text}

RECOMMENDATION CRITERIA:
- Focus on {types_text}
- Look for patterns in genres, themes, time periods, and styles
- Consider cross-references between items (e.g., same director, similar themes)
- Include some hidden gems, not just the most popular items
- Ensure variety while maintaining relevance
- Don't recommend items that appear in their liked list

Respond ONLY with a valid JSON array. Each object should have these exact keys:
- "title": string (the title of the recommended item)
- "media_type": string (one of: movie, tv_show, song, album, book, podcast, game)
- "reason": string (2-3 sentences explaining why they'd like it)
- "score": number (confidence score 1-10)
- "year": number or null (release year)
- "artist": string or null (for music)
- "director": string or null (for movies/TV)
- "genre": array of strings (up to 3 genres)

Example format:
[
  {{"title": "Example Movie", "media_type": "movie", "reason": "Based on your love of...", "score": 8.5, "year": 2020, "artist": null, "director": "Director Name", "genre": ["Drama", "Thriller"]}}
]"""

        # Call Claude API
        message = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )

        response_text = message.content[0].text

        # Parse JSON response
        try:
            # Try to extract JSON from the response
            json_start = response_text.find("[")
            json_end = response_text.rfind("]") + 1

            if json_start >= 0 and json_end > json_start:
                json_text = response_text[json_start:json_end]
                recommendations = json.loads(json_text)
            else:
                recommendations = json.loads(response_text)
        except json.JSONDecodeError:
            # If parsing fails, return empty list
            recommendations = []

        return prompt, recommendations


# Singleton instance
claude_client = ClaudeClient()
