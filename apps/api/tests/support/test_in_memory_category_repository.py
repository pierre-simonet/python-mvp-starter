import pytest

from api.application.category.category_repository import CategoryRepository
from support.contracts.category_repository_contract import CategoryRepositoryContract
from support.in_memory_category_repository import InMemoryCategoryRepository


class TestInMemoryCategoryRepository(CategoryRepositoryContract):
    @pytest.fixture
    def repository(self) -> CategoryRepository:
        return InMemoryCategoryRepository()
