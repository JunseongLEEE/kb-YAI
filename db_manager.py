import os
from tinydb import TinyDB, Query
from datetime import datetime
import time

class DatabaseManager:
    def __init__(self):
        self.db_dir = 'database'
        os.makedirs(self.db_dir, exist_ok=True)
        self.db = TinyDB(os.path.join(self.db_dir, 'debate_db.json'), 
                        indent=2, ensure_ascii=False)
        self.CommentQuery = Query()
    
    def save_comment(self, comment_data: dict):
        print(f"DB: Saving comment {comment_data.get('comment_id')}")
        self.db.insert(comment_data)
    
    def get_comment_by_id(self, comment_id: str) -> dict | None:
        return self.db.get(self.CommentQuery.comment_id == comment_id)
    
    def get_full_thread_by_id(self, thread_id: str) -> list[dict]:
        thread_comments = self.db.search(self.CommentQuery.thread_id == thread_id)
        return sorted(thread_comments, key=lambda x: x.get('timestamp', ''))
    
    def get_latest_comments(self, limit: int = 10) -> list[dict]:
        all_comments = self.db.all()
        return sorted(all_comments, key=lambda x: x.get('timestamp', ''), reverse=True)[:limit]
    
    def update_evaluation_tag(self, comment_id: str, evaluator_id: str, tag: str):
        print(f"DB: Updating evaluation for {comment_id} by {evaluator_id}")
        comment = self.get_comment_by_id(comment_id)
        if comment:
            if 'evaluation_tags' not in comment:
                comment['evaluation_tags'] = {}
            comment['evaluation_tags'][evaluator_id] = tag
            self.db.update({'evaluation_tags': comment['evaluation_tags']}, 
                          self.CommentQuery.comment_id == comment_id)
    
    def get_debate_statistics(self, thread_id: str) -> dict:
        comments = self.get_full_thread_by_id(thread_id)
        return {
            'total_comments': len(comments),
            'top_level_comments': len([c for c in comments if c.get('parent_id') is None]),
            'replies': len([c for c in comments if c.get('parent_id') is not None]),
            'participants': list(set([c['author_id'] for c in comments]))
        }
    
    def get_comments_by_author(self, thread_id: str, author_id: str) -> list[dict]:
        return self.db.search(
            (self.CommentQuery.thread_id == thread_id) & 
            (self.CommentQuery.author_id == author_id)
        )
    
    def get_recent_comments_by_thread(self, thread_id: str, limit: int = 5) -> list[dict]:
        thread_comments = self.get_full_thread_by_id(thread_id)
        return thread_comments[-limit:] if thread_comments else [] 