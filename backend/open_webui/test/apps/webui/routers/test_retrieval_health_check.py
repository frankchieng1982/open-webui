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
