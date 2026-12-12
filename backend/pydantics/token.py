from pydantic import BaseModel

class AccessToken(BaseModel):
    access_token: str # Chỉ có access token
    
class Token(BaseModel):
    access_token: str # Có cả access + refresh token
    refresh_token: str