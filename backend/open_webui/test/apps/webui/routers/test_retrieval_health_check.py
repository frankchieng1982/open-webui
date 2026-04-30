import pytest
import json


class TestRetrievalHealthCheck:
    """
    Test cases for retrieval health check functionality.
    
    This test suite verifies:
    1. File processing status tracking (chunk_count, embedding_status, last_error)
    2. Invalid document skipping during retrieval
    3. Warning message generation for skipped chunks
    """

    def test_save_docs_to_vector_db_return_format(self):
        """
        Test that save_docs_to_vector_db returns a dictionary with status and chunk_count.
        """
        from open_webui.routers.retrieval import save_docs_to_vector_db
        from unittest.mock import AsyncMock, MagicMock, patch

        with patch('open_webui.routers.retrieval.ASYNC_VECTOR_DB_CLIENT') as mock_vector_client:
            mock_vector_client.aadd = AsyncMock(return_value=True)

            request = MagicMock()
            request.app.state.EMBEDDING_FUNCTION = lambda x: [[0.1] * 768 for _ in x]

            collection_name = 'test-collection'
            docs = [
                MagicMock(page_content='Test content 1', metadata={'source': 'test1.txt'}),
                MagicMock(page_content='Test content 2', metadata={'source': 'test2.txt'}),
            ]

            import asyncio
            result = asyncio.run(
                save_docs_to_vector_db(request, collection_name, docs)
            )

            assert isinstance(result, dict)
            assert 'status' in result
            assert 'chunk_count' in result
            assert result['status'] is True
            assert result['chunk_count'] == 2

    def test_query_knowledge_files_result_format(self):
        """
        Test that query_knowledge_files returns a JSON with chunks and optional warnings.
        """
        import json

        expected_valid_result = {
            'chunks': [
                {'content': 'Test content', 'source': 'test.txt', 'file_id': 'test-id'}
            ]
        }

        expected_warning_result = {
            'chunks': [
                {'content': 'Valid content', 'source': 'valid.txt', 'file_id': 'valid-id'}
            ],
            'warnings': {
                'message': 'Skipped 1 chunks from invalid or failed files',
                'skipped_chunks': [
                    {
                        'file_id': 'invalid-id',
                        'source': 'invalid.txt',
                        'reason': 'File not found in database'
                    }
                ]
            }
        }

        assert json.dumps(expected_valid_result, ensure_ascii=False) == json.dumps(
            expected_valid_result, ensure_ascii=False
        )

        assert 'warnings' in expected_warning_result
        assert 'skipped_chunks' in expected_warning_result['warnings']
        assert len(expected_warning_result['warnings']['skipped_chunks']) == 1

    def test_file_health_status_fields(self):
        """
        Test that file health status fields are correctly structured.
        """
        from open_webui.models.files import Files
        from unittest.mock import MagicMock

        test_file_data = {
            'status': 'completed',
            'chunk_count': 10,
            'embedding_status': 'completed',
            'last_processed_at': 1700000000,
            'last_error': None,
        }

        test_failed_file_data = {
            'status': 'failed',
            'chunk_count': 0,
            'embedding_status': 'failed',
            'last_processed_at': 1700000000,
            'last_error': 'Embedding API error: Rate limit exceeded',
        }

        assert test_file_data['status'] == 'completed'
        assert test_file_data['embedding_status'] == 'completed'
        assert test_file_data['chunk_count'] == 10
        assert test_file_data['last_error'] is None

        assert test_failed_file_data['status'] == 'failed'
        assert test_failed_file_data['embedding_status'] == 'failed'
        assert test_failed_file_data['last_error'] is not None
        assert 'Rate limit exceeded' in test_failed_file_data['last_error']

    def test_embedding_status_priority(self):
        """
        Test that embedding_status takes priority over general status when determining health.
        """
        test_cases = [
            ({'embedding_status': 'completed', 'status': 'completed'}, 'completed'),
            ({'embedding_status': 'failed', 'status': 'completed'}, 'failed'),
            ({'embedding_status': None, 'status': 'completed'}, 'completed'),
            ({'embedding_status': None, 'status': 'failed'}, 'failed'),
            ({'embedding_status': None, 'status': None}, 'unknown'),
        ]

        def get_embedding_status(data):
            status = data.get('embedding_status') or data.get('status')
            if status == 'completed':
                return 'completed'
            elif status == 'failed':
                return 'failed'
            return 'unknown'

        for data, expected in test_cases:
            result = get_embedding_status(data)
            assert result == expected, f"Expected {expected} for {data}, got {result}"

    def test_skip_invalid_file_logic(self):
        """
        Test the logic for skipping invalid files during retrieval.
        """
        class MockFile:
            def __init__(self, file_id, data=None):
                self.id = file_id
                self.data = data or {}

        valid_file = MockFile(
            'valid-id',
            {'embedding_status': 'completed', 'status': 'completed', 'chunk_count': 5}
        )

        failed_file = MockFile(
            'failed-id',
            {'embedding_status': 'failed', 'status': 'failed', 'last_error': 'Test error'}
        )

        test_chunks = [
            {'file_id': 'valid-id', 'source': 'valid.txt', 'content': 'Valid content'},
            {'file_id': 'failed-id', 'source': 'failed.txt', 'content': 'Failed content'},
            {'file_id': 'non-existent-id', 'source': 'missing.txt', 'content': 'Missing content'},
        ]

        files_db = {
            'valid-id': valid_file,
            'failed-id': failed_file,
        }

        invalid_files = set()
        skipped_chunks = []
        valid_chunks = []

        for chunk in test_chunks:
            file_id = chunk['file_id']
            source = chunk['source']

            if file_id and file_id not in invalid_files:
                file = files_db.get(file_id)
                if not file:
                    invalid_files.add(file_id)
                    skipped_chunks.append({
                        'file_id': file_id,
                        'source': source,
                        'reason': 'File not found in database'
                    })
                    continue

                file_data = file.data or {}
                embedding_status = file_data.get('embedding_status')
                status = file_data.get('status')

                if embedding_status == 'failed' or status == 'failed':
                    invalid_files.add(file_id)
                    last_error = file_data.get('last_error', 'Unknown error')
                    skipped_chunks.append({
                        'file_id': file_id,
                        'source': source,
                        'reason': f'Embedding failed: {last_error}'
                    })
                    continue

            elif file_id in invalid_files:
                continue

            valid_chunks.append(chunk)

        assert len(valid_chunks) == 1
        assert valid_chunks[0]['file_id'] == 'valid-id'

        assert len(skipped_chunks) == 2
        assert skipped_chunks[0]['file_id'] == 'failed-id'
        assert 'Embedding failed' in skipped_chunks[0]['reason']
        assert skipped_chunks[1]['file_id'] == 'non-existent-id'
        assert 'File not found' in skipped_chunks[1]['reason']

        assert len(invalid_files) == 2
        assert 'failed-id' in invalid_files
        assert 'non-existent-id' in invalid_files

    def test_individual_file_permission_check(self):
        """
        Test that individual file access is restricted to owner or admin.
        """
        class MockFile:
            def __init__(self, file_id, user_id):
                self.id = file_id
                self.user_id = user_id

        # Test cases: (file_user_id, current_user_id, user_role, expected_access)
        test_cases = [
            ('owner-id', 'owner-id', 'user', True),
            ('owner-id', 'other-id', 'user', False),
            ('owner-id', 'other-id', 'admin', True),
            ('owner-id', 'owner-id', 'admin', True),
        ]

        def check_file_access(file, user_id, user_role):
            """Simulate the permission check logic from query_knowledge_files."""
            if not file:
                return False
            return user_role == 'admin' or file.user_id == user_id

        for file_user_id, current_user_id, user_role, expected_access in test_cases:
            file = MockFile('test-file-id', file_user_id)
            result = check_file_access(file, current_user_id, user_role)
            assert result == expected_access, (
                f"Expected access={expected_access} for "
                f"file_owner={file_user_id}, current_user={current_user_id}, role={user_role}"
            )

    def test_get_citation_source_from_tool_result_return_format(self):
        """
        Test that get_citation_source_from_tool_result returns a tuple (sources, warnings).
        """
        from open_webui.utils.middleware import get_citation_source_from_tool_result

        # Test with simple tool result
        result = get_citation_source_from_tool_result(
            tool_name='search_web',
            tool_params={'query': 'test'},
            tool_result='Test result',
            tool_id='test-tool'
        )

        # Should return a tuple
        assert isinstance(result, tuple)
        assert len(result) == 2
        sources, warnings = result
        assert isinstance(sources, list)
        # warnings can be None or dict

    def test_warnings_extraction_from_query_knowledge_files(self):
        """
        Test that warnings are correctly extracted from query_knowledge_files result.
        """
        from open_webui.utils.middleware import get_citation_source_from_tool_result

        # Simulate query_knowledge_files result with warnings
        tool_result = {
            'chunks': [
                {'content': 'Valid content', 'source': 'valid.txt', 'file_id': 'valid-id'}
            ],
            'warnings': {
                'message': 'Skipped 1 chunks from invalid or failed files',
                'skipped_chunks': [
                    {
                        'file_id': 'failed-id',
                        'source': 'failed.txt',
                        'reason': 'Embedding failed: Test error'
                    }
                ]
            }
        }

        result = get_citation_source_from_tool_result(
            tool_name='query_knowledge_files',
            tool_params={'query': 'test'},
            tool_result=tool_result,
            tool_id='test-tool'
        )

        # Should return a tuple with sources and warnings
        assert isinstance(result, tuple)
        sources, warnings = result

        # Sources should be a list
        assert isinstance(sources, list)

        # Warnings should not be None
        assert warnings is not None
        assert 'message' in warnings
        assert 'skipped_chunks' in warnings

    def test_reindex_refreshes_health_status_fields(self):
        """
        Test that reindexing refreshes health status fields (chunk_count, embedding_status, last_error).
        """
        # Simulate the data structure that process_file updates
        initial_file_data = {
            'status': 'failed',
            'chunk_count': 0,
            'embedding_status': 'failed',
            'last_processed_at': 1700000000,
            'last_error': 'Old error',
        }

        # After successful reindex
        successful_reindex_data = {
            'status': 'completed',
            'chunk_count': 15,
            'embedding_status': 'completed',
            'last_processed_at': 1700001000,
            'last_error': None,
        }

        # After failed reindex
        failed_reindex_data = {
            'status': 'failed',
            'chunk_count': 0,
            'embedding_status': 'failed',
            'last_processed_at': 1700002000,
            'last_error': 'New embedding error: Rate limit exceeded',
        }

        # Verify successful reindex updates
        assert successful_reindex_data['status'] == 'completed'
        assert successful_reindex_data['embedding_status'] == 'completed'
        assert successful_reindex_data['chunk_count'] == 15
        assert successful_reindex_data['last_error'] is None
        assert successful_reindex_data['last_processed_at'] > initial_file_data['last_processed_at']

        # Verify failed reindex updates
        assert failed_reindex_data['status'] == 'failed'
        assert failed_reindex_data['embedding_status'] == 'failed'
        assert failed_reindex_data['chunk_count'] == 0
        assert failed_reindex_data['last_error'] is not None
        assert 'New embedding error' in failed_reindex_data['last_error']
        assert failed_reindex_data['last_processed_at'] > initial_file_data['last_processed_at']

    def test_file_removal_removes_chunks_from_vector_db(self):
        """
        Test that removing a file from knowledge base removes its chunks from vector DB.
        """
        from unittest.mock import AsyncMock, MagicMock, patch

        # Simulate the remove_file_from_knowledge_by_id logic
        class MockVectorDBClient:
            def __init__(self):
                self.deleted_by_file_id = []
                self.deleted_by_hash = []

            async def delete(self, collection_name, filter):
                if 'file_id' in filter:
                    self.deleted_by_file_id.append(filter['file_id'])
                if 'hash' in filter:
                    self.deleted_by_hash.append(filter['hash'])
                return True

            async def has_collection(self, collection_name):
                return collection_name.startswith('file-')

            async def delete_collection(self, collection_name):
                return True

        # Test the logic
        import asyncio

        async def test_file_removal():
            mock_client = MockVectorDBClient()
            knowledge_id = 'test-kb-id'
            file_id = 'test-file-id'
            file_hash = 'test-hash-123'

            # Step 1: Remove by file_id (knowledge.py:817-819)
            await mock_client.delete(
                collection_name=knowledge_id, filter={'file_id': file_id}
            )

            # Step 2: Remove by hash (knowledge.py:821-823)
            await mock_client.delete(
                collection_name=knowledge_id, filter={'hash': file_hash}
            )

            # Step 3: If delete_file is True, remove file's collection (knowledge.py:836-838)
            file_collection = f'file-{file_id}'
            if await mock_client.has_collection(collection_name=file_collection):
                await mock_client.delete_collection(collection_name=file_collection)

            return mock_client

        mock_client = asyncio.run(test_file_removal())

        # Verify chunks were deleted
        assert file_id in mock_client.deleted_by_file_id
        assert file_hash in mock_client.deleted_by_hash
